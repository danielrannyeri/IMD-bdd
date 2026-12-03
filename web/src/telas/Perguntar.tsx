import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { api, type Resposta, type Saude } from "../api/cliente";
import { Aviso, Carregando, Desfecho, Vazio } from "../componentes/Estado";
import { Cartao, SeloStatus } from "../componentes/Pecas";
import { type Estado, executar } from "../ganchos/useConsulta";

/*
  F10 e F11. O diferencial do produto e o ponto de maior risco.

  Duas regras de interface aqui carregam regra de negocio. O SQL gerado fica
  sempre visivel, nunca atras de um botao de detalhes, porque e o que permite a
  quem recebe o numero conferir de onde ele veio. E quando o status nao e OK, o
  motivo aparece no lugar da tabela, mantendo o SQL a vista: as cercas impedem
  dano, nao impedem erro, e um SQL pode ser valido e semanticamente errado.
*/

const EXEMPLOS = [
  "qual a taxa de aprovacao de IMD0028 nos ultimos semestres",
  "quais componentes obrigatorios do curso de tecnologia da informacao mais reprovam",
  "quantas turmas de IMD0029 abriram em 2025.2 e qual a capacidade de cada uma",
];

export function Perguntar() {
  const [saude, setSaude] = useState<Saude | null>(null);
  const [pergunta, setPergunta] = useState("");
  const [sqlManual, setSqlManual] = useState("");
  const [estado, setEstado] = useState<Estado<Resposta> | null>(null);
  const [avaliada, setAvaliada] = useState<string | null>(null);
  const [erroAvaliacao, setErroAvaliacao] = useState<string | null>(null);

  useEffect(() => {
    executar<Saude>(() => api.GET("/api/v1/saude", {})).then((proximo) => {
      if (proximo.fase === "pronto") setSaude(proximo.dados);
    });
  }, []);

  const temModelo = saude?.modelo_configurado ?? false;
  const tamanho = pergunta.trim().length;
  const podeEnviar =
    tamanho >= 10 && tamanho <= 500 && (temModelo || sqlManual.trim().length > 0);

  async function perguntar() {
    setAvaliada(null);
    setErroAvaliacao(null);
    setEstado({ fase: "carregando" });
    const corpo: { pergunta: string; sql?: string } = { pergunta: pergunta.trim() };
    if (!temModelo && sqlManual.trim()) corpo.sql = sqlManual.trim();
    setEstado(
      await executar<Resposta>(() => api.POST("/api/v1/perguntas", { body: corpo })),
    );
  }

  async function avaliar(valor: "UTIL" | "INUTIL" | "ERRADA") {
    if (estado?.fase !== "pronto" || !estado.dados.id_consulta) return;
    const resultado = await executar(() =>
      api.PATCH("/api/v1/perguntas/{id_consulta}/avaliacao", {
        params: { path: { id_consulta: estado.dados.id_consulta! } },
        body: { avaliacao: valor },
      }),
    );
    if (resultado.fase === "pronto") {
      setAvaliada(valor);
    } else {
      setErroAvaliacao(
        resultado.fase === "erro_api" ? resultado.mensagem : "A API nao respondeu.",
      );
    }
  }

  return (
    <>
      <header className="cabecalho-tela">
        <h1>Pergunta em portugues</h1>
        <p>
          A pergunta vira uma consulta SQL de leitura, que roda num usuario de
          banco com permissao de SELECT em oito tabelas e tempo limite de cinco
          segundos. Nenhum registro da base e enviado ao modelo: ele recebe o
          esquema, nunca dado.
        </p>
      </header>

      {saude === null ? <Carregando texto="Verificando a API" /> : null}

      {saude !== null && !temModelo ? (
        <Aviso titulo="Modelo de linguagem nao configurado">
          A tela segue em modo manual: escreva o SQL e o pipeline percorre todos
          os outros passos, incluindo o validador e o registro do desfecho. Serve
          para demonstrar as cercas sem custo de API.
        </Aviso>
      ) : null}

      <Cartao funcao={temModelo ? "F10" : "F10 manual"} titulo="Sua pergunta">
        <div className="campo" style={{ marginBottom: "var(--r4)" }}>
          <input type="text" value={pergunta} onChange={(e) => setPergunta(e.target.value)}
                 placeholder="qual a taxa de aprovacao de IMD0028 nos ultimos semestres"
                 aria-label="Pergunta, de 10 a 500 caracteres" />
          <span className="nota">
            {tamanho} de 500 caracteres
            {tamanho > 0 && tamanho < 10 ? ", minimo de 10" : ""}
          </span>
        </div>

        {!temModelo ? (
          <div className="campo" style={{ marginBottom: "var(--r4)" }}>
            <span>SQL, somente SELECT ou WITH</span>
            <textarea rows={4} value={sqlManual}
                      onChange={(e) => setSqlManual(e.target.value)}
                      placeholder="SELECT situacao, count(*) FROM cursa WHERE codigo_componente = 'IMD0028' GROUP BY situacao" />
          </div>
        ) : null}

        <button type="button" className="botao" disabled={!podeEnviar} onClick={perguntar}>
          Perguntar
        </button>

        {temModelo ? (
          <div style={{ marginTop: "var(--r4)" }}>
            <span className="nota">Exemplos:</span>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "var(--r2)", marginTop: "var(--r2)" }}>
              {EXEMPLOS.map((exemplo) => (
                <button key={exemplo} type="button" className="botao botao-claro"
                        style={{ fontSize: "0.75rem", padding: "5px 10px" }}
                        onClick={() => setPergunta(exemplo)}>
                  {exemplo.length > 52 ? `${exemplo.slice(0, 51)}…` : exemplo}
                </button>
              ))}
            </div>
          </div>
        ) : null}
      </Cartao>

      {estado ? (
        <Cartao
          titulo="Resposta"
          acao={
            estado.fase === "pronto" ? <SeloStatus status={estado.dados.status} /> : undefined
          }
        >
          <Desfecho estado={estado} />

          {estado.fase === "pronto" ? (
            <>
              {/* Sempre visivel, nunca atras de um botao de detalhes. */}
              {estado.dados.sql_gerado ? (
                <>
                  <h3 style={{ marginBottom: "var(--r2)" }}>SQL executado</h3>
                  <pre className="sql">{estado.dados.sql_gerado}</pre>
                </>
              ) : null}

              {estado.dados.status === "OK" ? (
                <div style={{ marginTop: "var(--r5)" }}>
                  <ResultadoTabela resposta={estado.dados} />
                  <div style={{ marginTop: "var(--r5)" }}>
                    <h3 style={{ marginBottom: "var(--r2)" }}>Avaliar a resposta</h3>
                    <p className="nota" style={{ marginBottom: "var(--r3)" }}>
                      As cercas garantem que a consulta nao escreva, nao vaze e nao
                      derrube o banco. Nenhuma delas garante que ela responda a
                      pergunta certa, e e por isso que esta avaliacao existe.
                    </p>
                    <div style={{ display: "flex", gap: "var(--r2)", flexWrap: "wrap" }}>
                      {(["UTIL", "INUTIL", "ERRADA"] as const).map((valor) => (
                        <button key={valor} type="button"
                                className={`botao ${avaliada === valor ? "" : "botao-claro"}`}
                                onClick={() => avaliar(valor)}>
                          {valor}
                        </button>
                      ))}
                    </div>
                    {avaliada ? (
                      <p className="nota" style={{ marginTop: "var(--r2)" }}>
                        Avaliada como {avaliada}. Aparece no seu{" "}
                        <Link to="/historico">historico</Link>.
                      </p>
                    ) : null}
                    {erroAvaliacao ? (
                      <p className="nota" style={{ marginTop: "var(--r2)", color: "var(--critico)" }}>
                        {erroAvaliacao}
                      </p>
                    ) : null}
                  </div>
                </div>
              ) : estado.dados.erro ? (
                <div style={{ marginTop: "var(--r4)" }}>
                  <Aviso titulo={rotuloFalha(estado.dados.status)}>
                    {estado.dados.erro}
                  </Aviso>
                  <p className="nota" style={{ marginTop: "var(--r3)" }}>
                    A consulta foi registrada antes de executar, de proposito: se o
                    registro dependesse do sucesso, justamente os casos que
                    interessa medir nunca chegariam ao banco.
                  </p>
                </div>
              ) : null}
            </>
          ) : null}
        </Cartao>
      ) : null}
    </>
  );
}

function rotuloFalha(status: string) {
  if (status === "ERRO_VALIDACAO") return "Barrado pelo validador";
  if (status === "TEMPO_ESGOTADO") return "Tempo esgotado";
  if (status === "ERRO_SQL") return "O banco recusou o SQL";
  return "Sem SQL para executar";
}

function ResultadoTabela({ resposta }: { resposta: Resposta }) {
  const colunas = resposta.colunas ?? [];
  const linhas = resposta.linhas ?? [];

  if (linhas.length === 0) {
    return <Vazio>A consulta rodou sem erro e nao devolveu linha alguma.</Vazio>;
  }

  return (
    <>
      <h3 style={{ marginBottom: "var(--r2)" }}>
        Resultado
        <span className="etiqueta-funcao" style={{ marginLeft: "var(--r2)" }}>
          {linhas.length} {linhas.length === 1 ? "linha" : "linhas"}
        </span>
      </h3>
      <div className="envoltorio-tabela">
        <table>
          <thead>
            <tr>
              {colunas.map((coluna) => (
                <th key={coluna}>{coluna}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {linhas.map((linha, indice) => (
              <tr key={indice}>
                {linha.map((celula, posicao) => (
                  <td key={posicao}
                      className={typeof celula === "number" ? "numero" : undefined}>
                    {celula === null ? "—" : String(celula)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {linhas.length === 100 ? (
        <p className="nota" style={{ marginTop: "var(--r2)" }}>
          Teto de 100 linhas alcancado. O SQL e envelopado para forcar esse limite,
          o que funciona mesmo quando a consulta traz o seu proprio LIMIT.
        </p>
      ) : null}
    </>
  );
}
