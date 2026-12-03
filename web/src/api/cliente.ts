import createClient from "openapi-fetch";

import type { components, paths } from "./esquema";

/*
  Cliente tipado da API, gerado do OpenAPI que o FastAPI publica. Para regerar
  os tipos depois de mudar o contrato, com a API no ar:

    npm run tipos

  credentials "include" e o que leva o cookie de sessao assinado. O autor nunca
  viaja no corpo nem na query: bastaria trocar o valor para ler o historico de
  outra pessoa ou avaliar a consulta dela.

  baseUrl vazio em desenvolvimento, porque o proxy do Vite serve /api na mesma
  origem. Em producao entra VITE_API_URL.
*/
export const api = createClient<paths>({
  baseUrl: import.meta.env.VITE_API_URL ?? "",
  credentials: "include",
});

export type Esquema = components["schemas"];

/** Aprovacao total de F02. Com por_periodo a resposta e AprovacaoSerie. */
export type Aprovacao = Esquema["Aprovacao"];
export type AprovacaoSerie = Esquema["AprovacaoSerie"];
export type Componente = Esquema["Componente"];
export type ComponenteDetalhe = Esquema["ComponenteDetalhe"];
export type Cobertura = Esquema["Cobertura"];
export type Curso = Esquema["Curso"];
export type Diagnostico = Esquema["Diagnostico"];
export type Equivalencias = Esquema["Equivalencias"];
export type Equivalente = Esquema["Equivalente"];
/** Por que a materia esta na base: ECT/IMD, equivalente ou pre-requisito. */
export type OrigemEscopo = Componente["origem_escopo"];
export type SituacaoContagem = Esquema["SituacaoContagem"];
export type Gargalo = Esquema["Gargalo"];
export type ItemHistorico = Esquema["ItemHistorico"];
export type MaisCitado = Esquema["MaisCitado"];
export type Perfil = Esquema["Perfil"];
export type Preparo = Esquema["Preparo"];
export type Resposta = Esquema["Resposta"];
export type SemOferta = Esquema["SemOferta"];
export type Trilha = Esquema["Trilha"];
export type Turma = Esquema["Turma"];
export type Saude = Esquema["Saude"];
