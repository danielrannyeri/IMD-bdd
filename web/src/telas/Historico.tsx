import { Link } from "react-router-dom";

import { api, type ItemHistorico, type MaisCitado } from "../api/cliente";
import { Desfecho, Vazio } from "../componentes/Estado";
import { Cartao, SeloStatus, Tabela } from "../componentes/Pecas";
import { useConsulta } from "../ganchos/useConsulta";

/*
  F08 e F09.

  O historico e da sessao, nunca de um autor que a tela escolha: o identificador
  vem de cookie assinado no servidor, porque bastaria trocar um parametro para
  ler o historico de outra pessoa.
*/
export function Historico() {
  const minhas = useConsulta<ItemHistorico[]>(
    () => api.GET("/api/v1/perguntas", { params: { query: { limite: 20 } } }),
    [],
  );

  const citados = useConsulta<MaisCitado[]>(
    () => api.GET("/api/v1/perguntas/mais-citados", { params: { query: { limite: 10 } } }),
    [],
  );

  return (
    <>
      <header className="cabecalho-tela">
        <h1>Histórico</h1>
        <p>
          Toda pergunta é registrada antes de executar, com o desfecho, inclusive
          quando a execução falha. A distribuição desses desfechos é o que diz se
          a tradução feita pelo modelo está piorando.
        </p>
      </header>

      <Cartao titulo="Suas ultimas consultas" funcao="F08">
        <Desfecho estado={minhas} />
        {minhas.fase === "pronto" ? (
          minhas.dados.length === 0 ? (
            <Vazio>
              Esta sessao ainda nao fez nenhuma pergunta.{" "}
              <Link to="/perguntar">Faca a primeira</Link>.
            </Vazio>
          ) : (
            <Tabela
              colunas={[
                { chave: "id", titulo: "#", numero: true },
                { chave: "quando", titulo: "Quando" },
                { chave: "pergunta", titulo: "Pergunta" },
                { chave: "status", titulo: "Desfecho" },
                { chave: "avaliacao", titulo: "Avaliação" },
              ]}
            >
              {minhas.dados.map((item) => (
                <tr key={item.id_consulta}>
                  <td className="numero">{item.id_consulta}</td>
                  <td style={{ color: "var(--tinta-fraca)", whiteSpace: "nowrap" }}>
                    {new Date(item.data_hora).toLocaleString("pt-BR", {
                      dateStyle: "short",
                      timeStyle: "short",
                    })}
                  </td>
                  <td>
                    {item.pergunta}
                    {item.sql_gerado ? (
                      <pre className="sql" style={{ marginTop: "var(--r2)", fontSize: "0.75rem" }}>
                        {item.sql_gerado}
                      </pre>
                    ) : null}
                  </td>
                  <td><SeloStatus status={item.status_execucao} /></td>
                  <td style={{ color: "var(--tinta-fraca)" }}>
                    {item.avaliacao ?? "nao avaliada"}
                  </td>
                </tr>
              ))}
            </Tabela>
          )
        ) : null}
      </Cartao>

      <Cartao
        titulo="Componentes mais citados"
        funcao="F09"
        nota="A coluna sem erro mede a qualidade da traducao: e a proporcao de perguntas que citaram o componente e executaram sem falha."
      >
        <Desfecho estado={citados} />
        {citados.fase === "pronto" ? (
          citados.dados.length === 0 ? (
            <Vazio>
              Nenhuma pergunta citou um componente que existe na base ainda.
            </Vazio>
          ) : (
            <Tabela
              colunas={[
                { chave: "codigo", titulo: "Código" },
                { chave: "nome", titulo: "Nome" },
                { chave: "citacoes", titulo: "Citacoes", numero: true },
                { chave: "pct", titulo: "Sem erro", numero: true },
              ]}
            >
              {citados.dados.map((item) => (
                <tr key={item.codigo}>
                  <td className="codigo">
                    <Link to={`/componente/${item.codigo}`}>{item.codigo}</Link>
                  </td>
                  <td>{item.nome}</td>
                  <td className="numero">{item.citacoes}</td>
                  <td className="numero">
                    {item.pct_sem_erro === null ? "—" : `${item.pct_sem_erro}%`}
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
