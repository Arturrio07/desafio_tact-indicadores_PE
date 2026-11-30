// Evolução no tempo: o município contra a média da mesorregião e a de Pernambuco (até 3 linhas).
// Pontos estimados aparecem vazados. Cada linha tem o nome no fim, além da legenda.

import { useMemo } from 'react'

import type { Indicador } from '../../api/tipos'
import { useCores } from '../../tema/cores'
import { formatarValor } from '../../utils/formato'
import { eixoCategorias, eixoValores, FONTE, linhaTooltip, tooltipBase } from './comum'
import { Grafico } from './Grafico'

export interface SerieTemporal {
  nome: string
  pontos: { ano: number; valor: number; estimado?: boolean }[]
}

interface Props {
  series: SerieTemporal[]
  indicador: Indicador
}

export function GraficoSerie({ series, indicador }: Props) {
  const cores = useCores()

  const opcao = useMemo(() => {
    const anos = [...new Set(series.flatMap((s) => s.pontos.map((p) => p.ano)))].sort((a, b) => a - b)
    const formatar = (v: number) => formatarValor(v, indicador)

    return {
      grid: { left: 8, right: 150, top: 40, bottom: 8, containLabel: true },
      legend: {
        top: 0,
        left: 0,
        textStyle: { color: cores.texto2, fontFamily: FONTE },
        itemWidth: 16,
        itemHeight: 2,
      },
      tooltip: {
        ...tooltipBase(cores),
        trigger: 'axis',
        axisPointer: { type: 'line', lineStyle: { color: cores.eixo } },
        formatter: (itens: { axisValue: string; seriesIndex: number; value: number | null }[]) => {
          const linhas = itens
            .filter((i) => i.value !== null && i.value !== undefined)
            .map((i) => {
              const serie = series[i.seriesIndex]
              const ponto = serie.pontos.find((p) => String(p.ano) === i.axisValue)
              const rotulo = `${serie.nome}${ponto?.estimado ? ' (estimado)' : ''}`
              return linhaTooltip(rotulo, formatar(i.value as number), cores.series[i.seriesIndex])
            })
          return `<div style="font-weight:600;margin-bottom:4px">${itens[0]?.axisValue ?? ''}</div>${linhas.join('')}`
        },
      },
      xAxis: { type: 'category', data: anos.map(String), boundaryGap: false, ...eixoCategorias(cores) },
      yAxis: { ...eixoValores(cores, formatar), scale: true },
      series: series.map((serie, indice) => {
        const porAno = new Map(serie.pontos.map((p) => [p.ano, p]))
        return {
          name: serie.nome,
          type: 'line',
          connectNulls: true,
          lineStyle: { width: 2, color: cores.series[indice] },
          itemStyle: { color: cores.series[indice] },
          symbolSize: 8,
          data: anos.map((ano) => {
            const ponto = porAno.get(ano)
            if (!ponto) return null
            return { value: ponto.valor, symbol: ponto.estimado ? 'emptyCircle' : 'circle' }
          }),
          endLabel: {
            show: true,
            color: cores.texto2,
            fontFamily: FONTE,
            formatter: () => serie.nome,
          },
          // valores finais próximos: os nomes se afastam na vertical em vez de se sobrepor
          labelLayout: { moveOverlap: 'shiftY' },
        }
      }),
    }
  }, [series, indicador, cores])

  return (
    <Grafico
      opcao={opcao}
      altura={340}
      descricao={`Evolução de ${indicador.nome}: ${series.map((s) => s.nome).join(', ')}.`}
    />
  )
}
