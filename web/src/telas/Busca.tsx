import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { api, type Componente } from "../api/cliente";
import { Desfecho, Vazio } from "../componentes/Estado";
import { Cartao, Tabela } from "../componentes/Pecas";
import { SeloOrigem } from "../componentes/SeloOrigem";
import { type Estado, executar } from "../ganchos/useConsulta";

/*
  F01. A funcao mais chamada e a mais barata. Ela existe porque resolve o nome
  digitado para o codigo que todas as outras funcoes exigem.

  A busca so dispara com tres caracteres, como a spec pede, e espera 300 ms de
  silencio antes de chamar, para nao mandar um pedido por tecla.

  A ordem vem da API: materia da ECT e do IMD primeiro, depois as de fora que
  entram por equivalencia ou pre-requisito, e dentro de cada grupo a de oferta
  mais recente na frente. Quem digita "calculo" esta quase sempre atras da
  materia do proprio curso.

  O catalogo da UFRN guarda codigo aposentado com o mesmo nome do vigente:
  "mecanica dos solidos" casa com ECT1402, ECT2412 e ECT3412, e so o ultimo
  ainda abre turma. Os aposentados saem da lista por padrao, porque o aluno
  nao pode cursa-los, mas continuam achaveis de duas formas: pelo botao, e
  sempre que o termo digitado casa com o codigo. Quem procura ECT1402 tem o
  codigo na mao, provavelmente tirado do proprio historico, e receber "nenhuma
  materia" seria mentira.
*/
export function Busca() {
  const [termo, setTermo] = useState("");
  const [verSemOferta, setVerSemOferta] = useState(false);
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

  const abrir = (codigo: string) => navegar(`/componente/${codigo}`);

  return (
    <>
      <header className="cabecalho-tela">
        <h1>Busca de matéria</h1>
        <p>
          Procure pelo nome ou pelo código. A busca ignora acento e caixa e roda
          sobre um índice de trigramas, então acha por trecho do nome.
        </p>
      </header>

      <Cartao
        funcao="F01"
        titulo="Nome ou código"
        nota={
          "O Trilha cobre a Escola de Ciências e Tecnologia e o Instituto " +
          "Metrópole Digital. Matéria de outra unidade aparece quando serve de " +
          "equivalente ou é pré-requisito de uma dessas duas, e vem marcada."
        }
      >
        <div className="controles">
          <input type="search" value={termo} onChange={(e) => setTermo(e.target.value)}
                 placeholder="matemática elementar, IMD0028, cálculo..."
                 aria-label="Nome ou código da matéria, mínimo três caracteres"
                 autoFocus />
        </div>

        {termo.trim().length > 0 && termo.trim().length < 3 ? (
          <p className="nota">Digite ao menos três caracteres.</p>
        ) : null}

        {estado ? <Desfecho estado={estado} /> : null}

        {estado?.fase === "pronto" ? (
          estado.dados.length === 0 ? (
            <Vazio>
              Nenhuma matéria com esse nome ou código dentro do escopo. O Trilha
              cobre a graduação da ECT e do IMD, mais os equivalentes e os
              pré-requisitos dessas matérias. Pós-graduação, técnico e lato
              sensu ficam de fora, e o resto da UFRN também.
            </Vazio>
          ) : (
            <Tabela
              colunas={[
                { chave: "codigo", titulo: "Código" },
                { chave: "nome", titulo: "Nome" },
                { chave: "origem", titulo: "Origem" },
                { chave: "oferta", titulo: "Última oferta" },
                { chave: "unidade", titulo: "Unidade responsável" },
              ]}
            >
              {filtrar(estado.dados, termo, verSemOferta).map((item) => (
                <tr key={item.codigo} className="clicavel"
                    onClick={() => abrir(item.codigo)}
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") abrir(item.codigo);
                    }}>
                  <td className="codigo">{item.codigo}</td>
                  <td>{item.nome}</td>
                  <td><SeloOrigem origem={item.origem_escopo} /></td>
                  <td style={{ color: "var(--tinta-fraca)" }}>
                    {item.ultima_oferta ?? "nunca ofertada"}
                  </td>
                  <td style={{ color: "var(--tinta-fraca)" }}>
                    {item.unidade_responsavel ?? "não informada"}
                  </td>
                </tr>
              ))}
            </Tabela>
          )
        ) : null}

        {estado?.fase === "pronto" ? (
          <AvisoSemOferta
            itens={estado.dados}
            termo={termo}
            mostrando={verSemOferta}
            alternar={() => setVerSemOferta((valor) => !valor)}
          />
        ) : null}
      </Cartao>
    </>
  );
}

/** Casou pelo codigo, e nao pelo nome: quem digita o codigo quer aquele. */
function casouPeloCodigo(item: Componente, termo: string) {
  const limpo = termo.trim().toLowerCase();
  return limpo.length > 0 && item.codigo.toLowerCase().includes(limpo);
}

function filtrar(itens: Componente[], termo: string, incluirSemOferta: boolean) {
  if (incluirSemOferta) return itens;
  const vivas = itens.filter(
    (item) => item.ultima_oferta != null || casouPeloCodigo(item, termo));
  // Esconder tudo deixaria a tela dizendo "nenhuma matéria" quando ha materia,
  // e a mensagem de vazio fala de escopo, que seria o motivo errado.
  return vivas.length === 0 ? itens : vivas;
}

function AvisoSemOferta({
  itens, termo, mostrando, alternar,
}: {
  itens: Componente[];
  termo: string;
  mostrando: boolean;
  alternar: () => void;
}) {
  const escondiveis = itens.filter(
    (item) => item.ultima_oferta == null && !casouPeloCodigo(item, termo));
  if (escondiveis.length === 0) return null;
  if (filtrar(itens, termo, false).length === itens.length) return null;
  const quantas = escondiveis.length;
  return (
    <p className="nota">
      {mostrando
        ? `Mostrando também ${quantas} que não abrem turma na janela carregada. `
        : `${quantas} ${quantas === 1 ? "matéria não abre turma" :
            "matérias não abrem turma"} na janela carregada e ` +
          `${quantas === 1 ? "ficou" : "ficaram"} de fora. ` +
          "São códigos de currículo antigo, que o catálogo mantém. "}
      <button type="button" className="elo-nota" onClick={alternar}>
        {mostrando ? "mostrar só as ofertadas" : "mostrar mesmo assim"}
      </button>
    </p>
  );
}
