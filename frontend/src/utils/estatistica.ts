// Estatística usada na leitura dos dados (dispersão educação × PIB per capita).

/** Posições (1 = menor), com empates recebendo a média das posições que ocupam. */
export function postos(valores: number[]): number[] {
  const ordem = valores.map((valor, indice) => ({ valor, indice })).sort((a, b) => a.valor - b.valor)
  const resultado = new Array<number>(valores.length)
  let inicio = 0
  while (inicio < ordem.length) {
    let fim = inicio
    while (fim + 1 < ordem.length && ordem[fim + 1].valor === ordem[inicio].valor) fim++
    const postoMedio = (inicio + fim) / 2 + 1
    for (let i = inicio; i <= fim; i++) resultado[ordem[i].indice] = postoMedio
    inicio = fim + 1
  }
  return resultado
}

function pearson(x: number[], y: number[]): number {
  const media = (v: number[]) => v.reduce((a, b) => a + b, 0) / v.length
  const mx = media(x)
  const my = media(y)
  let cov = 0
  let vx = 0
  let vy = 0
  for (let i = 0; i < x.length; i++) {
    cov += (x[i] - mx) * (y[i] - my)
    vx += (x[i] - mx) ** 2
    vy += (y[i] - my) ** 2
  }
  return vx === 0 || vy === 0 ? Number.NaN : cov / Math.sqrt(vx * vy)
}

/**
 * Correlação de Spearman: a de Pearson calculada sobre os postos. Mede se uma variável tende a subir quando a
 * outra sobe, sem supor relação linear e sem se deixar levar por extremos (como o PIB per capita de polos
 * industriais). Devolve NaN com menos de 3 pares.
 */
export function spearman(x: number[], y: number[]): number {
  if (x.length !== y.length) throw new Error('as duas séries precisam ter o mesmo tamanho')
  if (x.length < 3) return Number.NaN
  return pearson(postos(x), postos(y))
}

/** Leitura em palavras da força de uma correlação (faixas usuais: 0,1 / 0,3 / 0,5). */
export function descreverCorrelacao(rho: number): string {
  if (Number.isNaN(rho)) return 'dados insuficientes'
  const forca = Math.abs(rho)
  const sentido = rho > 0 ? 'positiva' : 'negativa'
  if (forca < 0.1) return 'praticamente nenhuma relação'
  if (forca < 0.3) return `relação ${sentido} fraca`
  if (forca < 0.5) return `relação ${sentido} moderada`
  return `relação ${sentido} forte`
}

export function mediana(valores: number[]): number {
  if (valores.length === 0) return Number.NaN
  const ordenados = [...valores].sort((a, b) => a - b)
  const meio = Math.floor(ordenados.length / 2)
  return ordenados.length % 2 ? ordenados[meio] : (ordenados[meio - 1] + ordenados[meio]) / 2
}

export interface Comparacao {
  anoAnterior: number
  valorAnterior: number
  diferenca: number
  /** se a mudança é boa ou ruim depende do indicador (no abandono, subir é piorar); "neutro" quando não há lado bom */
  sentido: 'melhora' | 'piora' | 'estavel' | 'neutro'
}

/**
 * Compara o valor de um ano com o do ano anterior mais próximo que tem dado na série (no IDEB, bienal, é a
 * edição anterior). Devolve null se não houver ano anterior.
 */
export function compararComAnterior(
  serie: { ano: number; valor: number }[],
  ano: number,
  maiorMelhor: boolean | null,
): Comparacao | null {
  const atual = serie.find((p) => p.ano === ano)
  const anteriores = serie.filter((p) => p.ano < ano)
  if (!atual || anteriores.length === 0) return null
  const anterior = anteriores.reduce((a, b) => (b.ano > a.ano ? b : a))
  const diferenca = atual.valor - anterior.valor

  let sentido: Comparacao['sentido'] = 'neutro'
  if (maiorMelhor !== null) {
    if (diferenca === 0) sentido = 'estavel'
    else sentido = diferenca > 0 === maiorMelhor ? 'melhora' : 'piora'
  }
  return { anoAnterior: anterior.ano, valorAnterior: anterior.valor, diferenca, sentido }
}
