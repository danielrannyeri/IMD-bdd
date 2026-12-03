import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { api, type Componente } from "../api/cliente";
import { Desfecho, Vazio } from "../componentes/Estado";
import { Cartao, Tabela } from "../componentes/Pecas";
import { type Estado, executar } from "../ganchos/useConsulta";

/*
  F01. A funcao mais chamada e a mais barata. Ela existe porque resolve o nome
  digitado para o codigo que todas as outras funcoes exigem.

  A busca so dispara com tres caracteres, como a spec pede, e espera 300 ms de
  silencio antes de chamar, para nao mandar um pedido por tecla.
*/
export function Busca() {
  const [termo, setTermo] = useState("");
  const [estado, setEstado] = useState<Estado<Componente[]> | null>(null);
  const navegar = useNavigate();

  useEffect(() => {
    const limpo = termo.trim();
    if (limpo.length < 3) {
      setEstado(null);
      return;
    }
    let descartado = false;
    setEstado({ fase: "carregando" });
    const temporizador = setTimeout(() => {
      executar<Componente[]>(() =>
        api.GET("/api/v1/componentes", { params: { query: { q: limpo, limite: 20 } } }),
      ).then((proximo) => {
        if (!descartado) setEstado(proximo);
      });
    }, 300);
    return () => {
      descartado = true;
      clearTimeout(temporizador);
    };
  }, [termo]);

  return (
    <>
      <header className="cabecalho-tela">
        <h1>Busca de componente</h1>
        <p>
          Procure pelo nome ou pelo codigo. A busca ignora acento e caixa, e roda
          sobre um indice de trigramas, o que permite achar por trecho do nome.
        </p>
      </header>

      <Cartao funcao="F01" titulo="Nome ou codigo">
        <div className="controles">
          <input type="search" value={termo} onChange={(e) => setTermo(e.target.value)}
                 placeholder="matematica elementar, IMD0028, calculo..."
                 aria-label="Nome ou codigo do componente, minimo tres caracteres"
                 autoFocus />
        </div>

        {termo.trim().length > 0 && termo.trim().length < 3 ? (
          <p className="nota">Digite ao menos tres caracteres.</p>
        ) : null}

        {estado ? <Desfecho estado={estado} /> : null}

        {estado?.fase === "pronto" ? (
          estado.dados.length === 0 ? (
            <Vazio>
              Nenhum componente com esse nome ou codigo. A base cobre so a
              graduacao: pos-graduacao, tecnico e lato sensu ficam fora do escopo.
            </Vazio>
          ) : (
            <Tabela
              colunas={[
                { chave: "codigo", titulo: "Codigo" },
                { chave: "nome", titulo: "Nome" },
                { chave: "unidade", titulo: "Unidade responsavel" },
              ]}
            >
              {estado.dados.map((item) => (
                <tr key={item.codigo} className="clicavel"
                    onClick={() => navegar(`/componente/${item.codigo}`)}
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") navegar(`/componente/${item.codigo}`);
                    }}>
                  <td className="codigo">{item.codigo}</td>
                  <td>{item.nome}</td>
                  <td style={{ color: "var(--tinta-fraca)" }}>
                    {item.unidade_responsavel ?? "nao informada"}
                  </td>
                </tr>
              ))}
            </Tabela>
          )
        ) : null}
      </Cartao>
    </>
  );
}
