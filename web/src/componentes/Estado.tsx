import type { ReactNode } from "react";

import type { Estado } from "../ganchos/useConsulta";

/*
  Os quatro estados, cada um com aparencia propria.

  Estado nunca e cor sozinha: cada caixa carrega icone e titulo, de modo que a
  diferenca entre "a API esta fora do ar" e "a API recusou a consulta" leia sem
  depender de distinguir laranja de vermelho.
*/

function IconeRede() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
         strokeLinecap="round" aria-hidden="true">
      <path d="M1 1l22 22" />
      <path d="M16.7 11.1a6 6 0 0 1 3.3 1.7" />
      <path d="M5 12.8a9.9 9.9 0 0 1 3.9-2.3" />
      <path d="M2 8.8a15 15 0 0 1 4.2-2.6" />
      <path d="M10.7 5.1A15 15 0 0 1 22 8.8" />
      <path d="M8.5 16.4a4 4 0 0 1 5-.4" />
      <circle cx="12" cy="20" r="0.6" fill="currentColor" stroke="none" />
    </svg>
  );
}

function IconeRecusa() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
         strokeLinecap="round" aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <path d="M12 8v4" />
      <path d="M12 16h.01" />
    </svg>
  );
}

function IconeVazio() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
         strokeLinecap="round" aria-hidden="true">
      <circle cx="11" cy="11" r="7" />
      <path d="M20 20l-4.3-4.3" />
    </svg>
  );
}

export function IconeAtencao() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
         strokeLinecap="round" aria-hidden="true">
      <path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" />
      <path d="M12 9v4" />
      <path d="M12 17h.01" />
    </svg>
  );
}

export function Carregando({ texto = "Consultando a base" }: { texto?: string }) {
  return (
    <div className="estado estado-carregando" role="status" aria-live="polite">
      <span className="pulso" />
      <span>
        <span className="estado-titulo">{texto}</span>
      </span>
    </div>
  );
}

/** Vazio nao e erro. Cada tela passa a frase que explica o que faltou. */
export function Vazio({ children }: { children: ReactNode }) {
  return (
    <div className="estado estado-vazio">
      <IconeVazio />
      <span className="estado-corpo">{children}</span>
    </div>
  );
}

export function Aviso({ titulo, children }: { titulo: string; children?: ReactNode }) {
  return (
    <div className="estado estado-aviso">
      <IconeAtencao />
      <span>
        <span className="estado-titulo">{titulo}</span>
        {children ? <span className="estado-corpo">{children}</span> : null}
      </span>
    </div>
  );
}

/**
 * Desenha o estado quando ele nao e "pronto", e devolve null quando e, para a
 * tela seguir com os dados.
 */
export function Desfecho<T>({ estado }: { estado: Estado<T> }) {
  if (estado.fase === "carregando") return <Carregando />;

  if (estado.fase === "erro_rede") {
    return (
      <div className="estado estado-rede" role="alert">
        <IconeRede />
        <span>
          <span className="estado-titulo">A API nao respondeu</span>
          <span className="estado-corpo">{estado.mensagem}</span>
        </span>
      </div>
    );
  }

  if (estado.fase === "erro_api") {
    return (
      <div className="estado estado-api" role="alert">
        <IconeRecusa />
        <span>
          <span className="estado-titulo">
            A API recusou a consulta{estado.status ? ` (HTTP ${estado.status})` : ""}
          </span>
          <span className="estado-corpo">{estado.mensagem}</span>
        </span>
      </div>
    );
  }

  return null;
}
