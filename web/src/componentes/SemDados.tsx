import type { Aprovacao, Diagnostico } from "../api/cliente";

/*
  Por que esta materia aparece sem numero.

  Era o buraco mais visivel do sistema: uma materia sem turma, uma com turma
  cancelada e uma com oito matriculas mostravam exatamente o mesmo vazio, e o
  vazio parecia defeito. As tres situacoes sao diferentes e pedem respostas
  diferentes do aluno, entao cada uma ganha a sua frase e os seus numeros.

  O componente nunca inventa: toda frase vem de dominio.EXPLICACAO, do lado do
  servidor, onde o piso de amostra e as listas de situacao ja moram.
*/

const TITULOS: Record<Diagnostico["motivo"], string> = {
  SEM_TURMA: "Nunca abriu turma na janela carregada",
  TURMA_SEM_MATRICULA: "Abriu turma, mas sem matrícula publicada",
  SEM_DESFECHO: "Há matrícula, mas nenhuma com situação final",
  AMOSTRA_INSUFICIENTE: "Poucas matrículas para calcular porcentagem",
  COMPLETO: "",
};

function IconeSemDado() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <path d="M8 12h8" />
    </svg>
  );
}

export function SemDados({ diagnostico }: { diagnostico: Diagnostico }) {
  if (diagnostico.motivo === "COMPLETO") return null;

  const { turmas, periodos_com_turma, matriculas, encerradas } = diagnostico;
  return (
    <div className="estado estado-sem-dado">
      <IconeSemDado />
      <span>
        <span className="estado-titulo">{TITULOS[diagnostico.motivo]}</span>
        <span className="estado-corpo">{diagnostico.explicacao}</span>

        {/* O que a base de fato tem. Fica depois da frase porque o numero
            confirma a explicacao, e sozinho nao explicaria nada. */}
        <span className="contagens">
          <span><strong>{turmas}</strong> turmas</span>
          <span><strong>{periodos_com_turma}</strong> períodos com oferta</span>
          <span><strong>{matriculas}</strong> matrículas</span>
          <span><strong>{encerradas}</strong> encerradas</span>
        </span>

        {diagnostico.primeira_oferta ? (
          <span className="estado-corpo">
            Ofertada de {diagnostico.primeira_oferta} a {diagnostico.ultima_oferta}.
          </span>
        ) : null}
      </span>
    </div>
  );
}

/**
 * Situacao nova na fonte, que nenhum indicador conta.
 *
 * Fica separado do bloco acima porque nao e ausencia de dado: e dado presente
 * que a regra atual nao sabe classificar. Some quando o grupo decide onde a
 * situacao entra, e enquanto nao decide precisa aparecer, senao a matricula
 * desaparece da conta sem deixar rastro.
 */
export function SituacoesForaDaConta({ diagnostico }: { diagnostico: Diagnostico }) {
  const fora = diagnostico.situacoes.filter((item) => item.fora_das_listas);
  if (fora.length === 0) return null;
  return (
    <p className="nota nota-alerta">
      {diagnostico.nao_classificadas} matrículas têm situação que nenhum
      indicador conta, porque ela não está em nenhuma das listas de domínio:{" "}
      {fora.map((item) => `${item.situacao} (${item.quantas})`).join(", ")}.
    </p>
  );
}

/**
 * De que situacoes a taxa saiu.
 *
 * Prestacao de contas do numero. Quem desconfia da taxa abre isto e confere a
 * origem dela, sem precisar acreditar na palavra da tela.
 *
 * As duas janelas sao diferentes de proposito, e e por isso que a diferenca
 * precisa estar escrita: o cartao usa os ultimos N periodos encerrados, porque
 * taxa de dez anos atras nao ajuda quem vai se matricular agora; a tabela abre
 * a janela inteira, porque a pergunta "de onde sai este numero" so se responde
 * mostrando toda situacao publicada. Sem a frase, os dois totais pareceriam
 * contradicao.
 */
export function ContasDaTaxa(
  { diagnostico, taxa }: { diagnostico: Diagnostico; taxa?: Aprovacao | null },
) {
  if (diagnostico.situacoes.length === 0) return null;
  const inteiro = (valor: number) => valor.toLocaleString("pt-BR");
  const janela = taxa?.janela
    ? ` (${taxa.janela.de} a ${taxa.janela.ate})`
    : "";
  return (
    <details className="contas">
      <summary>De onde sai este número</summary>

      {taxa ? (
        <p className="nota">
          O cartão acima conta só os <strong>últimos {taxa.periodos} períodos
          encerrados</strong>: {inteiro(taxa.aprovados)} aprovações em{" "}
          {inteiro(taxa.encerradas)} matrículas encerradas. A tabela abaixo abre
          a <strong>janela inteira carregada</strong>{janela}, onde há{" "}
          {inteiro(diagnostico.encerradas)} encerradas. Os dois totais não
          coincidem por isso, e não por erro de conta: mexa no controle de
          períodos para aproximar um do outro.
        </p>
      ) : null}
      <table className="tabela-contas">
        <thead>
          <tr>
            <th>Situação publicada</th>
            <th className="numero">Matrículas</th>
            <th>Entra como</th>
          </tr>
        </thead>
        <tbody>
          {diagnostico.situacoes.map((item) => (
            <tr key={item.situacao}>
              <td>{item.situacao}</td>
              <td className="numero">{item.quantas}</td>
              <td>
                {item.conta_como_aprovacao ? (
                  <span className="papel papel-aprovacao">aprovação</span>
                ) : item.conta_como_retencao ? (
                  <span className="papel papel-retencao">retenção</span>
                ) : item.fora_das_listas ? (
                  <span className="papel papel-fora">fora das listas</span>
                ) : (
                  <span className="papel">não efetivada</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="nota">
        A taxa divide aprovação pela soma de aprovação e retenção. Matrícula não
        efetivada não entra em nenhum dos dois lados, e por isso o total aqui é
        maior que o denominador.
      </p>
    </details>
  );
}
