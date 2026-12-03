import { useState } from "react";
import { Link } from "react-router-dom";

import {
  api,
  type Curso,
  type Esquema,
  type Gargalo,
  type Perfil,
  type SemOferta,
  type Turma,
} from "../api/cliente";
import { BarrasRanqueadas, type ItemBarra } from "../componentes/BarrasRanqueadas";
import { ColunasSemestre } from "../componentes/ColunasSemestre";
import { Desfecho, Vazio } from "../componentes/Estado";
import { Campo, Cartao, Medidor, Tabela } from "../componentes/Pecas";
import { SeloAmostra } from "../componentes/SeloAmostra";
import { useConsulta } from "../ganchos/useConsulta";

/* F03, F05, F06 e F07. A visao de diagnostico da coordenacao. */

const ABAS = [
  { chave: "gargalos", rotulo: "Gargalos do curriculo", funcao: "F03" },
  { chave: "concorrencia", rotulo: "Concorrencia por vaga", funcao: "F05" },
  { chave: "sem-oferta", rotulo: "Componentes sem oferta", funcao: "F06" },
  { chave: "perfil", rotulo: "Desempenho por perfil", funcao: "F07" },
] as const;

type Aba = (typeof ABAS)[number]["chave"];

export function Coordenacao() {
  const [aba, setAba] = useState<Aba>("gargalos");
  const cursos = useConsulta<Curso[]>(() => api.GET("/api/v1/cursos", {}), []);

  return (
    <>
      <header className="cabecalho-tela">
        <h1>Visao da coordenacao</h1>
        <p>
          Quatro diagnosticos sobre a estrutura curricular. O seletor lista
          apenas cursos com curriculo carregado: o portal publica 473 estruturas
          curriculares contra 1.760 referenciadas, e os demais devolveriam tela
          vazia sem explicar por que.
        </p>
      </header>

      <div className="alternador" role="tablist" aria-label="Diagnosticos"
           style={{ marginBottom: "var(--r5)" }}>
        {ABAS.map((item) => (
          <button key={item.chave} type="button" role="tab"
                  aria-pressed={aba === item.chave}
                  onClick={() => setAba(item.chave)}>
            {item.rotulo}
          </button>
        ))}
      </div>

      <Desfecho estado={cursos} />

      {cursos.fase === "pronto" ? (
        cursos.dados.length === 0 ? (
          <Vazio>
            Nenhum curso com curriculo carregado. Rode a carga com{" "}
            <code>python etl\carregar.py</code>.
          </Vazio>
        ) : (
          <>
            {aba === "gargalos" ? <AbaGargalos cursos={cursos.dados} /> : null}
            {aba === "concorrencia" ? <AbaConcorrencia /> : null}
            {aba === "sem-oferta" ? <AbaSemOferta cursos={cursos.dados} /> : null}
            {aba === "perfil" ? <AbaPerfil /> : null}
          </>
        )
      ) : null}
    </>
  );
}

function SeletorCurso({
  cursos,
  valor,
  onChange,
}: {
  cursos: Curso[];
  valor: number;
  onChange: (id: number) => void;
}) {
  return (
    <Campo rotulo="Curso">
      <select value={valor} onChange={(e) => onChange(Number(e.target.value))}>
        {cursos.map((curso) => (
          <option key={curso.id_curso} value={curso.id_curso}>
            {curso.nome}
          </option>
        ))}
      </select>
    </Campo>
  );
}

function AbaGargalos({ cursos }: { cursos: Curso[] }) {
  const [idCurso, setIdCurso] = useState(cursos[0].id_curso);
  const [semestre, setSemestre] = useState(0);
  const [periodos, setPeriodos] = useState(5);
  const [limite, setLimite] = useState(10);
  const [obrigatorios, setObrigatorios] = useState(true);

  const estado = useConsulta<Gargalo[]>(
    () =>
      api.GET("/api/v1/cursos/{id_curso}/gargalos", {
        params: {
          path: { id_curso: idCurso },
          query: {
            semestre: semestre || undefined,
            periodos,
            limite,
            somente_obrigatorios: obrigatorios,
          },
        },
      }),
    [idCurso, semestre, periodos, limite, obrigatorios],
  );

  const semestres = useConsulta<Esquema["SemestreCurriculo"][]>(
    () =>
      api.GET("/api/v1/cursos/{id_curso}/semestres", {
        params: {
          path: { id_curso: idCurso },
          query: { periodos, somente_obrigatorios: obrigatorios },
        },
      }),
    [idCurso, periodos, obrigatorios],
  );

  const itens: ItemBarra[] =
    estado.fase === "pronto"
      ? estado.dados.map((g) => ({
          chave: g.codigo,
          rotulo: g.codigo,
          apoio: g.nome,
          valor: g.taxa_retencao,
          detalhe: `${g.retidos} retidos em ${g.encerradas} encerradas`,
          fragil: g.amostra_insuficiente,
        }))
      : [];

  return (
    <Cartao titulo="Gargalos do curriculo" funcao="F03">
      <div className="controles">
        <SeletorCurso cursos={cursos} valor={idCurso} onChange={setIdCurso} />
        <Campo rotulo="Semestre (0 = todos)">
          <input type="number" min={0} max={12} value={semestre} style={{ width: 86 }}
                 onChange={(e) => setSemestre(Number(e.target.value))} />
        </Campo>
        <Campo rotulo={`Periodos: ${periodos}`}>
          <input type="range" min={1} max={15} value={periodos}
                 onChange={(e) => setPeriodos(Number(e.target.value))} />
        </Campo>
        <Campo rotulo={`Linhas: ${limite}`}>
          <input type="range" min={1} max={50} value={limite}
                 onChange={(e) => setLimite(Number(e.target.value))} />
        </Campo>
        <label className="caixa-marcar">
          <input type="checkbox" checked={obrigatorios}
                 onChange={(e) => setObrigatorios(e.target.checked)} />
          Somente obrigatorios
        </label>
      </div>

      {/* Onde o curso trava, antes de qual materia trava. */}
      <h3 style={{ marginBottom: "var(--r2)" }}>
        Onde o curriculo trava
      </h3>
      <p className="nota" style={{ marginBottom: "var(--r3)" }}>
        Retencao somada dos componentes de cada semestre sugerido. Responde onde
        a reprovacao se acumula na estrutura, nao qual materia a causa.
      </p>
      <Desfecho estado={semestres} />
      {semestres.fase === "pronto" ? (
        <ColunasSemestre itens={semestres.dados} />
      ) : null}

      <h3 style={{ marginTop: "var(--r6)", marginBottom: "var(--r3)" }}>
        Componentes com maior retencao
      </h3>

      <Desfecho estado={estado} />

      {estado.fase === "pronto" ? (
        estado.dados.length === 0 ? (
          <Vazio>
            Nenhum componente deste recorte tem matricula encerrada na janela
            escolhida. Aumente os periodos ou tire o filtro de semestre.
          </Vazio>
        ) : (
          <>
            <BarrasRanqueadas itens={itens} />
            <div style={{ marginTop: "var(--r5)" }}>
              <Tabela
                colunas={[
                  { chave: "codigo", titulo: "Codigo" },
                  { chave: "nome", titulo: "Nome" },
                  { chave: "sem", titulo: "Semestre", numero: true },
                  { chave: "retidos", titulo: "Retidos", numero: true },
                  { chave: "enc", titulo: "Encerradas", numero: true },
                  { chave: "taxa", titulo: "Retencao", numero: true },
                  { chave: "amostra", titulo: "Amostra" },
                ]}
              >
                {estado.dados.map((g) => (
                  <tr key={g.codigo}>
                    <td className="codigo">
                      <Link to={`/componente/${g.codigo}`}>{g.codigo}</Link>
                    </td>
                    <td>{g.nome}</td>
                    <td className="numero">{g.semestre_sugerido ?? "—"}</td>
                    <td className="numero">{g.retidos}</td>
                    <td className="numero">{g.encerradas}</td>
                    <td className="numero">
                      {g.taxa_retencao === null ? "—" : `${g.taxa_retencao}%`}
                    </td>
                    <td><SeloAmostra fragil={g.amostra_insuficiente} /></td>
                  </tr>
                ))}
              </Tabela>
            </div>
            <p className="nota" style={{ marginTop: "var(--r3)" }}>
              A coluna e taxa de retencao, nao de reprovacao: trancamento entra no
              encerramento, entao o complemento da aprovacao se chama retencao.
            </p>
          </>
        )
      ) : null}
    </Cartao>
  );
}

function AbaConcorrencia() {
  const [codigo, setCodigo] = useState("IMD0028");
  const [ano, setAno] = useState(2025);
  const [periodo, setPeriodo] = useState(2);

  const estado = useConsulta<Turma[]>(
    () =>
      api.GET("/api/v1/componentes/{codigo}/turmas", {
        params: { path: { codigo: codigo.trim().toUpperCase() }, query: { ano, periodo } },
      }),
    [codigo, ano, periodo],
    codigo.trim().length >= 3,
  );

  return (
    <Cartao titulo="Concorrencia por vaga" funcao="F05">
      <div className="controles">
        <Campo rotulo="Codigo do componente">
          <input type="text" value={codigo} onChange={(e) => setCodigo(e.target.value)}
                 style={{ width: 140 }} />
        </Campo>
        <Campo rotulo="Ano">
          <input type="number" min={2019} max={2025} value={ano} style={{ width: 96 }}
                 onChange={(e) => setAno(Number(e.target.value))} />
        </Campo>
        <Campo rotulo="Periodo">
          <input type="number" min={1} max={6} value={periodo} style={{ width: 86 }}
                 onChange={(e) => setPeriodo(Number(e.target.value))} />
        </Campo>
      </div>

      <Desfecho estado={estado} />

      {estado.fase === "pronto" ? (
        estado.dados.length === 0 ? (
          <Vazio>
            Este componente nao abriu turma de graduacao em {ano}.{periodo}.
          </Vazio>
        ) : (
          <>
            <Tabela
              colunas={[
                { chave: "turma", titulo: "Turma" },
                { chave: "cap", titulo: "Capacidade", numero: true },
                { chave: "mat", titulo: "Matriculados", numero: true },
                { chave: "razao", titulo: "Por vaga" },
                { chave: "situacao", titulo: "Situacao" },
                { chave: "horarios", titulo: "Horarios" },
              ]}
            >
              {estado.dados.map((turma) => (
                <tr key={turma.codigo_turma}>
                  <td className="codigo">{turma.codigo_turma}</td>
                  <td className="numero">{turma.capacidade ?? "—"}</td>
                  <td className="numero">{turma.matriculados}</td>
                  <td><Medidor razao={turma.por_vaga} /></td>
                  <td style={{ color: "var(--tinta-fraca)" }}>{turma.situacao ?? "—"}</td>
                  <td style={{ color: "var(--tinta-fraca)", fontSize: "0.75rem" }}>
                    {turma.horarios ?? "nao informado"}
                  </td>
                </tr>
              ))}
            </Tabela>
            <p className="nota" style={{ marginTop: "var(--r3)" }}>
              Matriculados conta quem ocupa vaga. Solicitacao indeferida, cancelada
              ou excluida nao ocupa, e por isso nao entra aqui. E a unica funcao que
              aceita o periodo em andamento, porque mede o presente.
            </p>
          </>
        )
      ) : null}
    </Cartao>
  );
}

function AbaSemOferta({ cursos }: { cursos: Curso[] }) {
  const [idCurso, setIdCurso] = useState(cursos[0].id_curso);
  const [ano, setAno] = useState(2025);
  const [periodo, setPeriodo] = useState(2);
  const [obrigatorios, setObrigatorios] = useState(true);

  const estado = useConsulta<SemOferta[]>(
    () =>
      api.GET("/api/v1/cursos/{id_curso}/sem-oferta", {
        params: {
          path: { id_curso: idCurso },
          query: { ano, periodo, somente_obrigatorios: obrigatorios },
        },
      }),
    [idCurso, ano, periodo, obrigatorios],
  );

  return (
    <Cartao titulo="Componentes sem oferta" funcao="F06">
      <div className="controles">
        <SeletorCurso cursos={cursos} valor={idCurso} onChange={setIdCurso} />
        <Campo rotulo="Ano">
          <input type="number" min={2019} max={2025} value={ano} style={{ width: 96 }}
                 onChange={(e) => setAno(Number(e.target.value))} />
        </Campo>
        <Campo rotulo="Periodo">
          <input type="number" min={1} max={6} value={periodo} style={{ width: 86 }}
                 onChange={(e) => setPeriodo(Number(e.target.value))} />
        </Campo>
        <label className="caixa-marcar">
          <input type="checkbox" checked={obrigatorios}
                 onChange={(e) => setObrigatorios(e.target.checked)} />
          Somente obrigatorios
        </label>
      </div>

      <Desfecho estado={estado} />

      {estado.fase === "pronto" ? (
        estado.dados.length === 0 ? (
          <Vazio>
            Todo componente do curriculo abriu turma em {ano}.{periodo}. Nada a
            reportar, e isso e resposta, nao falta de dado.
          </Vazio>
        ) : (
          <>
            <Tabela
              colunas={[
                { chave: "codigo", titulo: "Codigo" },
                { chave: "nome", titulo: "Nome" },
                { chave: "sem", titulo: "Semestre sugerido", numero: true },
              ]}
            >
              {estado.dados.map((item) => (
                <tr key={item.codigo}>
                  <td className="codigo">
                    <Link to={`/componente/${item.codigo}`}>{item.codigo}</Link>
                  </td>
                  <td>{item.nome}</td>
                  <td className="numero">{item.semestre_sugerido ?? "—"}</td>
                </tr>
              ))}
            </Tabela>
            <p className="nota" style={{ marginTop: "var(--r3)" }}>
              E a unica funcao que procura ausencia em vez de presenca.
            </p>
          </>
        )
      ) : null}
    </Cartao>
  );
}

function AbaPerfil() {
  const [codigo, setCodigo] = useState("IMD0028");

  const estado = useConsulta<Perfil>(
    () =>
      api.GET("/api/v1/componentes/{codigo}/perfil", {
        params: { path: { codigo: codigo.trim().toUpperCase() } },
      }),
    [codigo],
    codigo.trim().length >= 3,
  );

  return (
    <Cartao titulo="Desempenho por perfil" funcao="F07">
      <div className="controles">
        <Campo rotulo="Codigo do componente">
          <input type="text" value={codigo} onChange={(e) => setCodigo(e.target.value)}
                 style={{ width: 140 }} />
        </Campo>
      </div>

      <p className="nota" style={{ marginBottom: "var(--r3)" }}>
        Separa se o problema e do componente ou de um publico especifico, o que
        importa em componente de servico que recebe aluno de dezenas de cursos.
      </p>

      <Desfecho estado={estado} />

      {estado.fase === "pronto" ? (
        estado.dados.cursos.length === 0 ? (
          <Vazio>Sem matricula encerrada para este componente na janela carregada.</Vazio>
        ) : (
          <>
            <Tabela
              colunas={[
                { chave: "curso", titulo: "Curso de origem" },
                { chave: "aprov", titulo: "Aprovados", numero: true },
                { chave: "enc", titulo: "Encerradas", numero: true },
                { chave: "taxa", titulo: "Aprovacao", numero: true },
                { chave: "amostra", titulo: "Amostra" },
              ]}
            >
              {estado.dados.cursos.map((item) => (
                <tr key={item.curso}>
                  <td>{item.curso}</td>
                  <td className="numero">{item.aprovados}</td>
                  <td className="numero">{item.encerradas}</td>
                  <td className="numero">
                    {item.taxa_aprovacao === null ? "—" : `${item.taxa_aprovacao}%`}
                  </td>
                  <td><SeloAmostra fragil={item.amostra_insuficiente} /></td>
                </tr>
              ))}
            </Tabela>
            <p className="nota" style={{ marginTop: "var(--r3)" }}>{estado.dados.nota}</p>
          </>
        )
      ) : null}
    </Cartao>
  );
}
