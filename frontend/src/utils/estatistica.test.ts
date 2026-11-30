import { describe, expect, it } from 'vitest'

import { descreverCorrelacao, mediana, postos, spearman } from './estatistica'

describe('postos', () => {
  it('dá a média das posições aos empates', () => {
    expect(postos([10, 30, 20, 20])).toEqual([1, 4, 2.5, 2.5])
  })
})

describe('spearman', () => {
  it('é 1 quando a ordem é a mesma, mesmo sem relação linear', () => {
    expect(spearman([1, 2, 3, 4, 5], [1, 4, 9, 16, 1000])).toBeCloseTo(1)
  })

  it('é -1 quando a ordem é invertida', () => {
    expect(spearman([1, 2, 3, 4], [40, 30, 20, 10])).toBeCloseTo(-1)
  })

  it('não se deixa levar por um extremo, ao contrário da correlação linear', () => {
    // um "polo industrial" com PIB enorme e resultado baixo
    const pib = [10, 11, 12, 13, 14, 15, 1000]
    const ideb = [4.0, 4.2, 4.4, 4.6, 4.8, 5.0, 3.0]
    expect(spearman(pib, ideb)).toBeGreaterThan(0.2)
  })

  it('devolve NaN com menos de 3 pares', () => {
    expect(spearman([1, 2], [1, 2])).toBeNaN()
  })
})

describe('descreverCorrelacao', () => {
  it.each([
    [0.04, 'praticamente nenhuma relação'],
    [-0.2, 'relação negativa fraca'],
    [0.4, 'relação positiva moderada'],
    [-0.7, 'relação negativa forte'],
  ])('%s → %s', (rho, texto) => {
    expect(descreverCorrelacao(rho)).toBe(texto)
  })
})

describe('mediana', () => {
  it('com quantidade par, é a média dos dois do meio', () => {
    expect(mediana([4, 1, 3, 2])).toBe(2.5)
  })
})
