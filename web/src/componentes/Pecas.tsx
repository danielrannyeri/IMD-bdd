import type { ReactNode } from "react";

/* Pecas pequenas e reusadas, sem estado proprio. */

export function Cartao({
  titulo,
  funcao,
  acao,
  nota,
  children,
}: {
  titulo?: string;
  funcao?: string;
  acao?: ReactNode;
  nota?: string;
  children: ReactNode;
}) {
  return (
    <section className="cartao">
      {titulo ? (
        <div className="cartao-cabeca">
          <h2>
            {titulo}
            {funcao ? <span className="etiqueta-funcao">{funcao}</span> : null}
          </h2>
          {acao}
        </div>
      ) : null}
      {children}
      {nota ? <p className="nota" style={{ marginTop: "var(--r3)" }}>{nota}</p> : null}
    </section>
  );
}

export function Metrica({
  rotulo,
  valor,
  pe,
}: {
  rotulo: string;
  valor: ReactNode;
  pe?: string;
}) {
  return (
    <div className="metrica">
      <span className="metrica-rotulo">{rotulo}</span>
      {/* Numero grande e solto fica com figuras proporcionais; tabulares sao
          reservadas para coluna que precisa alinhar na vertical. */}
      <span className="metrica-valor">{valor}</span>
      {pe ? <span className="metrica-pe">{pe}</span> : null}
    </div>
  );
}

/**
 * Medidor de ocupacao da turma.
 *
 * A trilha e um passo mais claro da propria rampa azul, para o estado ler ao
 * longo da barra inteira. O preenchimento muda de cor na severidade: azul
 * abaixo da capacidade, atencao quando enche, critico quando passa.
 */
export function Medidor({ razao }: { razao: number | null }) {
  if (razao === null) {
    return <span className="nota">capacidade nao declarada</span>;
  }
  const largura = Math.min(100, razao * 100);
  const classe =
    razao > 1 ? "medidor-excedido" : razao >= 0.95 ? "medidor-cheio" : "";
  return (
    <div className="medidor">
      <div className="medidor-trilha"
           role="meter"
           aria-valuenow={razao}
           aria-valuemin={0}
           aria-valuemax={Math.max(1, razao)}
           aria-label="matriculados por vaga">
        <div className={`medidor-preenchido ${classe}`} style={{ width: `${largura}%` }} />
      </div>
      <span className="medidor-valor">{razao.toFixed(2)}</span>
    </div>
  );
}

export function Campo({
  rotulo,
  children,
}: {
  rotulo: string;
  children: ReactNode;
}) {
  return (
    <label className="campo">
      <span>{rotulo}</span>
      {children}
    </label>
  );
}

export function Tabela({
  colunas,
  children,
}: {
  colunas: { chave: string; titulo: string; numero?: boolean }[];
  children: ReactNode;
}) {
  return (
    <div className="envoltorio-tabela">
      <table>
        <thead>
          <tr>
            {colunas.map((coluna) => (
              <th key={coluna.chave} className={coluna.numero ? "numero" : undefined}>
                {coluna.titulo}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

export function SeloStatus({ status }: { status: string }) {
  const classe =
    status === "OK" ? "selo-ok"
      : status === "TEMPO_ESGOTADO" ? "selo-espera"
        : status === "EM_EXECUCAO" ? "selo-espera"
          : "selo-falha";
  return <span className={`selo-situacao ${classe}`}>{status}</span>;
}
