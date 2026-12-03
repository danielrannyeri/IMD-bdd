import { useCallback, useEffect, useState } from "react";

/*
  Os quatro estados que toda tela precisa distinguir.

  Carregando, vazio, erro de rede e erro da API sao coisas diferentes e devem
  parecer diferentes. Vazio nao e erro: componente sem pre-requisito, ou sem
  matricula no recorte, e resposta legitima e merece uma frase propria.

  "vazio" nao e fase deste gancho de proposito. Se fosse, o gancho teria de
  decidir o que conta como vazio, e isso depende do dominio de cada resposta.
  A fase e "pronto" com os dados, e cada tela diz a sua frase.
*/
export type Estado<T> =
  | { fase: "carregando" }
  | { fase: "pronto"; dados: T }
  | { fase: "erro_rede"; mensagem: string }
  | { fase: "erro_api"; mensagem: string; status: number };

/** Chama a API uma vez e trata os desfechos possiveis. */
export async function executar<T>(
  chamada: () => Promise<{ data?: T; error?: unknown; response?: Response }>,
): Promise<Estado<T>> {
  try {
    const { data, error, response } = await chamada();
    if (error !== undefined && error !== null) {
      const mensagem =
        typeof error === "object" && error !== null && "erro" in error
          ? String((error as { erro: unknown }).erro)
          : "A API recusou a consulta.";
      return { fase: "erro_api", mensagem, status: response?.status ?? 0 };
    }
    if (data === undefined) {
      return { fase: "erro_api", mensagem: "Resposta vazia da API.", status: response?.status ?? 0 };
    }
    return { fase: "pronto", dados: data };
  } catch {
    // Nenhuma resposta chegou: a API esta fora do ar, ou a rede caiu. E um
    // problema diferente de a API ter recusado a consulta.
    return {
      fase: "erro_rede",
      mensagem:
        "Nao foi possivel falar com a API. Confira se ela esta no ar em " +
        "http://localhost:8000 (uvicorn api.main:app --port 8000).",
    };
  }
}

/**
 * Busca sempre que as dependencias mudarem.
 *
 * O pedido anterior e descartado quando outro comeca, para que uma resposta
 * lenta nao sobrescreva uma recente. Sem isso, mexer num controle duas vezes
 * seguidas pode deixar a tela mostrando o resultado do primeiro ajuste.
 */
export function useConsulta<T>(
  chamada: () => Promise<{ data?: T; error?: unknown; response?: Response }>,
  dependencias: unknown[],
  ativo = true,
): Estado<T> & { recarregar: () => void } {
  const [estado, setEstado] = useState<Estado<T>>({ fase: "carregando" });
  const [gatilho, setGatilho] = useState(0);

  useEffect(() => {
    if (!ativo) return;
    let descartado = false;
    setEstado({ fase: "carregando" });
    executar(chamada).then((proximo) => {
      if (!descartado) setEstado(proximo);
    });
    return () => {
      descartado = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...dependencias, gatilho, ativo]);

  const recarregar = useCallback(() => setGatilho((n) => n + 1), []);
  return { ...estado, recarregar };
}
