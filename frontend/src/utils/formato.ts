import type { Etapa, Indicador, Rede } from '../api/tipos'

export const NOMES_ETAPA: Record<Etapa, string> = {
  AI: 'Anos iniciais',
  AF: 'Anos finais',
  EM: 'Ensino médio',
  GERAL: 'Geral',
}

export const NOMES_REDE: Record<Rede, string> = {
  PUBLICA: 'Pública',
  MUNICIPAL: 'Municipal',
  ESTADUAL: 'Estadual',
  FEDERAL: 'Federal',
  PRIVADA: 'Privada',
  TOTAL: 'Total',
}

type FormatoDoIndicador = Pick<Indicador, 'unidade' | 'casas_decimais'>

/** Número no padrão brasileiro, com as casas decimais do catálogo e a unidade: "5,4", "12,3%", "R$ 18.250,40". */
export function formatarValor(valor: number | null | undefined, indicador: FormatoDoIndicador): string {
  if (valor === null || valor === undefined) return '—'
  const numero = valor.toLocaleString('pt-BR', {
    minimumFractionDigits: indicador.casas_decimais,
    maximumFractionDigits: indicador.casas_decimais,
  })
  if (indicador.unidade === '%') return `${numero}%`
  if (indicador.unidade === 'R$') return `R$ ${numero}`
  return numero
}

/** Valor curto para eixos e legendas: "1,5 mi", "18 mil". */
export function formatarCompacto(valor: number): string {
  return valor.toLocaleString('pt-BR', { notation: 'compact', maximumFractionDigits: 1 })
}

/** "Anos iniciais · Pública"; vazio quando o indicador não tem recorte (população, PIB). */
export function descreverRecorte(etapa: Etapa, rede: Rede): string {
  if (etapa === 'GERAL') return ''
  return `${NOMES_ETAPA[etapa]} · rede ${NOMES_REDE[rede].toLowerCase()}`
}

/** Texto vindo da API, para o HTML dos tooltips do ECharts. */
export function escaparHtml(texto: string): string {
  return texto
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
}

/** Compara nomes ignorando acento e maiúsculas: "sao jose" encontra "São José". */
export function normalizarBusca(texto: string): string {
  // NFD separa a letra do acento ("ã" vira "a" + "~"); depois os acentos são removidos
  return texto
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
    .trim()
}

/** Nome do indicador no meio de uma frase: "taxa de abandono", mas "IDEB observado" (sigla continua maiúscula). */
export function nomeNaFrase(nome: string): string {
  // \p{Lu} = letra maiúscula, inclusive acentuada
  const comecaComSigla = /^\p{Lu}{2}/u.test(nome)
  return comecaComSigla ? nome : nome.charAt(0).toLowerCase() + nome.slice(1)
}
