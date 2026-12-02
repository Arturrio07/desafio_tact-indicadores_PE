import { describe, expect, it } from 'vitest'

import {
  descreverRecorte,
  escaparHtml,
  formatarDiferenca,
  formatarValor,
  nomeNaFrase,
  normalizarBusca,
} from './formato'

describe('formatarValor', () => {
  it('usa vírgula decimal e as casas do catálogo', () => {
    expect(formatarValor(5.38, { unidade: 'índice', casas_decimais: 1 })).toBe('5,4')
  })

  it('acrescenta a unidade', () => {
    expect(formatarValor(12.3, { unidade: '%', casas_decimais: 1 })).toBe('12,3%')
    expect(formatarValor(18250.4, { unidade: 'R$', casas_decimais: 2 })).toBe('R$ 18.250,40')
    expect(formatarValor(1538314, { unidade: 'pessoas', casas_decimais: 0 })).toBe('1.538.314')
  })

  it('mostra traço quando não há valor', () => {
    expect(formatarValor(null, { unidade: '%', casas_decimais: 1 })).toBe('—')
  })
})

describe('descreverRecorte', () => {
  it('descreve etapa e rede, e nada para indicadores sem recorte', () => {
    expect(descreverRecorte('AI', 'PUBLICA')).toBe('Anos iniciais · rede pública')
    expect(descreverRecorte('GERAL', 'TOTAL')).toBe('')
  })
})

describe('normalizarBusca', () => {
  it('ignora acento e maiúscula', () => {
    expect(normalizarBusca('  São José do EGITO ')).toBe('sao jose do egito')
  })
})

describe('escaparHtml', () => {
  it('neutraliza HTML vindo dos dados', () => {
    expect(escaparHtml('<b>"x" & y</b>')).toBe('&lt;b&gt;&quot;x&quot; &amp; y&lt;/b&gt;')
  })
})

describe('nomeNaFrase', () => {
  it('põe a inicial em minúscula, mas mantém siglas', () => {
    expect(nomeNaFrase('Taxa de abandono')).toBe('taxa de abandono')
    expect(nomeNaFrase('IDEB observado')).toBe('IDEB observado')
  })
})

describe('formatarDiferenca', () => {
  it('mostra o sinal e, em percentuais, pontos percentuais', () => {
    expect(formatarDiferenca(0.6, { unidade: 'índice', casas_decimais: 1 })).toBe('+0,6')
    expect(formatarDiferenca(-1.24, { unidade: '%', casas_decimais: 1 })).toBe('−1,2 p.p.')
    expect(formatarDiferenca(850, { unidade: 'R$', casas_decimais: 2 })).toBe('+R$ 850,00')
    expect(formatarDiferenca(0, { unidade: 'índice', casas_decimais: 1 })).toBe('0,0')
  })
})
