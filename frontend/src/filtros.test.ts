import { describe, expect, it } from 'vitest'

import type { Indicador, RecorteDisponivel } from './api/tipos'
import { anoMaisProximo, resolverFiltros } from './filtros'

function indicador(codigo: string, recortes: RecorteDisponivel[]): Indicador {
  return {
    codigo,
    nome: codigo,
    descricao: '',
    calculo: '',
    unidade: '%',
    categoria: 'educacao',
    maior_melhor: true,
    casas_decimais: 1,
    agregacao: 'MEDIA',
    metodo_agregacao: '',
    fonte: { sigla: 'INEP', nome: '', url: '' },
    recortes,
  }
}

const IDEB = indicador('ideb', [
  { etapa: 'AF', rede: 'PUBLICA', anos: [2021, 2023] },
  { etapa: 'AI', rede: 'MUNICIPAL', anos: [2021, 2023] },
  { etapa: 'AI', rede: 'PUBLICA', anos: [2019, 2021, 2023] },
])
const POPULACAO = indicador('populacao', [{ etapa: 'GERAL', rede: 'TOTAL', anos: [2022, 2023, 2024] }])
const CATALOGO = [POPULACAO, IDEB]

describe('resolverFiltros', () => {
  it('sem nada na URL: IDEB, anos iniciais, rede pública e o último ano', () => {
    const filtros = resolverFiltros(CATALOGO, {})!
    expect([filtros.indicador.codigo, filtros.etapa, filtros.rede, filtros.ano]).toEqual([
      'ideb',
      'AI',
      'PUBLICA',
      2023,
    ])
    expect(filtros.opcoes).toEqual({
      etapas: ['AI', 'AF'],
      redes: ['PUBLICA', 'MUNICIPAL'],
      anos: [2019, 2021, 2023],
    })
  })

  it('respeita escolhas válidas', () => {
    const filtros = resolverFiltros(CATALOGO, { etapa: 'AI', rede: 'MUNICIPAL', ano: '2021' })!
    expect([filtros.etapa, filtros.rede, filtros.ano]).toEqual(['AI', 'MUNICIPAL', 2021])
  })

  it('troca escolhas que não existem no recorte pelo padrão', () => {
    // anos finais não tem rede municipal, e 2019 não existe em AF
    const filtros = resolverFiltros(CATALOGO, { etapa: 'AF', rede: 'MUNICIPAL', ano: 2019 })!
    expect([filtros.etapa, filtros.rede, filtros.ano]).toEqual(['AF', 'PUBLICA', 2023])
  })

  it('indicador sem recorte usa GERAL e TOTAL', () => {
    const filtros = resolverFiltros(CATALOGO, { indicador: 'populacao' })!
    expect([filtros.etapa, filtros.rede, filtros.ano]).toEqual(['GERAL', 'TOTAL', 2024])
  })

  it('indicador pedido sem dados (carga pela metade) cai no IDEB', () => {
    const catalogo = [...CATALOGO, indicador('taxa_abandono', [])]
    const filtros = resolverFiltros(catalogo, { indicador: 'taxa_abandono', etapa: 'AF' })!
    expect([filtros.indicador.codigo, filtros.etapa]).toEqual(['ideb', 'AF'])
  })

  it('sem IDEB carregado, usa o primeiro indicador que tem dados', () => {
    const filtros = resolverFiltros([indicador('ideb', []), POPULACAO], {})!
    expect(filtros.indicador.codigo).toBe('populacao')
  })

  it('devolve null quando nenhum indicador tem dados', () => {
    expect(resolverFiltros([indicador('ideb', []), indicador('populacao', [])], {})).toBeNull()
  })
})

describe('anoMaisProximo', () => {
  it('pega o último ano até o pedido, ou o primeiro se todos forem posteriores', () => {
    expect(anoMaisProximo([2019, 2020, 2021, 2022, 2023], 2025)).toBe(2023)
    expect(anoMaisProximo([2019, 2021, 2023], 2022)).toBe(2021)
    expect(anoMaisProximo([2019, 2021], 2005)).toBe(2019)
    expect(anoMaisProximo([], 2020)).toBeNull()
  })
})
