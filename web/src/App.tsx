import { useEffect, useState } from "react";
import { NavLink, Navigate, Route, Routes } from "react-router-dom";

import { api, type Cobertura, type Saude } from "./api/cliente";
import { executar } from "./ganchos/useConsulta";
import { Busca } from "./telas/Busca";
import { Componente } from "./telas/Componente";
import { Coordenacao } from "./telas/Coordenacao";
import { Historico } from "./telas/Historico";
import { Perguntar } from "./telas/Perguntar";

const TELAS = [
  { para: "/", rotulo: "Busca", icone: Lupa },
  { para: "/perguntar", rotulo: "Pergunta em português", icone: Fala },
  { para: "/coordenacao", rotulo: "Coordenação", icone: Painel },
  { para: "/historico", rotulo: "Histórico", icone: Relogio },
];

export default function App() {
  const [saude, setSaude] = useState<Saude | null>(null);
  const [cobertura, setCobertura] = useState<Cobertura | null>(null);

  useEffect(() => {
    executar<Saude>(() => api.GET("/api/v1/saude", {})).then((estado) => {
      if (estado.fase === "pronto") setSaude(estado.dados);
    });
    // A lacuna da janela e informacao de rodape, nao de tela: vale para todo
    // numero do sistema, entao fica uma vez na lateral em vez de repetida em
    // cada grafico.
    executar<Cobertura>(() => api.GET("/api/v1/cobertura", {})).then((estado) => {
      if (estado.fase === "pronto") setCobertura(estado.dados);
    });
  }, []);

  return (
    <div className="moldura">
      <aside className="lateral">
        <div className="marca">
          <Sinal />
          <span>
            Trilha
            <br />
            <span className="marca-nota">ECT e IMD · UFRN</span>
          </span>
        </div>

        <nav className="navegacao" aria-label="Telas">
          {TELAS.map(({ para, rotulo, icone: Icone }) => (
            <NavLink key={para} to={para} end={para === "/"}>
              <Icone />
              {rotulo}
            </NavLink>
          ))}
        </nav>

        <div className="rodape-lateral">
          {saude ? (
            <>
              <span>
                Janela carregada
                <br />
                <strong style={{ color: "var(--tinta)" }}>
                  {saude.janela ? `${saude.janela.de} a ${saude.janela.ate}` : "sem dados"}
                </strong>
                {cobertura ? (
                  <>
                    <br />
                    <span>
                      {cobertura.periodos.length} períodos com oferta
                    </span>
                  </>
                ) : null}
              </span>

              {/* A lacuna aparece declarada. Um grafico que pula de 2023.2
                  para 2024.2 sem explicacao parece defeito do sistema quando
                  e defeito da fonte. */}
              {cobertura && cobertura.ausentes.length > 0 ? (
                <span className="lacuna" title={cobertura.nota}>
                  <strong>Não carregado:</strong> {cobertura.ausentes.join(", ")}
                </span>
              ) : null}

              <span>
                {saude.modelo_configurado
                  ? "Modelo de linguagem configurado"
                  : "Sem modelo: perguntas em modo manual"}
              </span>
            </>
          ) : (
            <span>Verificando a API...</span>
          )}
          <BotaoTema />
          <span>
            Dados públicos do Portal de Dados Abertos da UFRN, restritos à
            Escola de Ciências e Tecnologia e ao Instituto Metrópole Digital.
            Cada carga substitui o período inteiro, então todo número vale para
            a janela acima.
          </span>
        </div>
      </aside>

      <main className="conteudo">
        <Routes>
          <Route path="/" element={<Busca />} />
          <Route path="/componente/:codigo" element={<Componente />} />
          <Route path="/perguntar" element={<Perguntar />} />
          <Route path="/coordenacao" element={<Coordenacao />} />
          <Route path="/historico" element={<Historico />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}

/* O tema e escolhido, nao e inversao automatica. O botao vence a preferencia do
   sistema operacional nos dois sentidos, e a escolha fica no navegador. */
function BotaoTema() {
  const [tema, setTema] = useState<"sistema" | "claro" | "escuro">(() => {
    const salvo = localStorage.getItem("trilha-tema");
    return salvo === "claro" || salvo === "escuro" ? salvo : "sistema";
  });

  useEffect(() => {
    if (tema === "sistema") {
      document.documentElement.removeAttribute("data-tema");
      localStorage.removeItem("trilha-tema");
    } else {
      document.documentElement.setAttribute("data-tema", tema);
      localStorage.setItem("trilha-tema", tema);
    }
  }, [tema]);

  const proximo = tema === "escuro" ? "claro" : tema === "claro" ? "sistema" : "escuro";
  const nomes = { sistema: "Tema do sistema", claro: "Tema claro", escuro: "Tema escuro" };


  return (
    <button type="button" className="botao-tema" onClick={() => setTema(proximo)}>
      {tema === "escuro" ? <Lua /> : tema === "claro" ? <Sol /> : <Monitor />}
      {nomes[tema]}
    </button>
  );
}

function Sinal() {
  return (
    <svg className="marca-sinal" viewBox="0 0 24 24" fill="none" stroke="currentColor"
         strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="5.5" cy="18.5" r="2.5" />
      <circle cx="12" cy="12" r="2.5" />
      <circle cx="18.5" cy="5.5" r="2.5" />
      <path d="M7.4 16.6 10.1 14" />
      <path d="M13.9 10.1 16.6 7.4" />
    </svg>
  );
}

function Lupa() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
         strokeLinecap="round" aria-hidden="true">
      <circle cx="11" cy="11" r="7" />
      <path d="M20 20l-4.3-4.3" />
    </svg>
  );
}

function Fala() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 9.9 9.9 0 0 1-3.5-.6L3 21l1.7-5a8.2 8.2 0 0 1-.7-3.5 8.4 8.4 0 0 1 8.4-8.4 8.4 8.4 0 0 1 8.6 8.4z" />
    </svg>
  );
}

function Painel() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
         strokeLinecap="round" aria-hidden="true">
      <path d="M4 20V10" />
      <path d="M10 20V4" />
      <path d="M16 20v-7" />
      <path d="M22 20H2" />
    </svg>
  );
}

function Relogio() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
         strokeLinecap="round" aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3.5 2" />
    </svg>
  );
}

function Sol() {
  return (
    <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor"
         strokeWidth="2" strokeLinecap="round" aria-hidden="true">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
    </svg>
  );
}

function Lua() {
  return (
    <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor"
         strokeWidth="2" strokeLinecap="round" aria-hidden="true">
      <path d="M21 12.8A8.5 8.5 0 1 1 11.2 3a6.6 6.6 0 0 0 9.8 9.8z" />
    </svg>
  );
}

function Monitor() {
  return (
    <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor"
         strokeWidth="2" strokeLinecap="round" aria-hidden="true">
      <rect x="2" y="4" width="20" height="13" rx="2" />
      <path d="M8 21h8M12 17v4" />
    </svg>
  );
}
