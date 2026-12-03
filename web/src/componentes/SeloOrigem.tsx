import type { OrigemEscopo } from "../api/cliente";
import { ORIGENS } from "../origem";

/*
  Selo que diz por que a materia esta na base.

  O sistema cobre a Escola de Ciencias e Tecnologia e o Instituto Metropole
  Digital. Materia de outra unidade entra por dois motivos, e os dois importam
  para o aluno: ou ela serve de troca para uma do nucleo, ou e exigida antes
  de uma do nucleo. Sem o selo, as tres apareceriam na mesma lista como se
  fossem a mesma coisa, e o aluno escolheria no escuro.

  O selo nao usa cor sozinha: cada origem tem rotulo proprio e titulo legivel
  por leitor de tela.
*/
export function SeloOrigem({ origem }: { origem: OrigemEscopo }) {
  const dados = ORIGENS[origem];
  if (!dados) return null;
  return (
    <span className={`selo-origem ${dados.classe}`} title={dados.titulo}>
      {dados.rotulo}
    </span>
  );
}
