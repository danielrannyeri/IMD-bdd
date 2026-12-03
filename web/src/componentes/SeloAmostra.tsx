import { IconeAtencao } from "./Estado";

/*
  R14 na tela, e nao so no JSON.

  A marca existe para impedir que um numero vindo de oito matriculas apareca com
  a mesma aparencia de um numero vindo de dezenas de milhares. Por isso ela leva
  icone e palavra, nunca cor sozinha.
*/
export function SeloAmostra({ fragil }: { fragil: boolean }) {
  if (!fragil) {
    return (
      <span className="selo-situacao selo-ok">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"
             strokeLinecap="round" aria-hidden="true">
          <path d="M20 6 9 17l-5-5" />
        </svg>
        suficiente
      </span>
    );
  }
  return (
    <span className="selo-situacao" style={{ color: "var(--grave)" }}>
      <IconeAtencao />
      insuficiente
    </span>
  );
}
