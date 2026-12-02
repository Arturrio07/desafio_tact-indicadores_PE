// Dispersão indicador educacional × PIB per capita. Forma "ênfase": os municípios que fazem mais com menos
// ficam em cor; os demais, em cinza. As medianas dividem o gráfico em quadrantes.

import { useCallback, useMemo } from 'react'

import type { Indicador } from '../../api/tipos'
import { useCores } from '../../tema/cores'
import { formatarCompacto, formatarValor } from '../../utils/formato'
import { eixoValores, FONTE, linhaTooltip, tituloTooltip, tooltipBase } from './comum'
import { Grafico } from './Grafico'

export interface PontoDispersao {
  codigo: number
  nome: string
  /** PIB per capita */
  x: number
  /** indicador educacional */
  y: number
  destacado: boolean
  estimado: boolean
}

interface Props {
  pontos: PontoDispersao[]
  indicadorX: Indicador
  indicadorY: Indicador
  medianaX: number
  medianaY: number
  rotuloDestaque: string
  aoClicarMunicipio: (codigo: number) => void
}

export function GraficoDispersao(props: Props) {
  const { pontos, indicadorX, indicadorY, medianaX, medianaY, rotuloDestaque, aoClicarMunicipio } = props
  const cores = useCores()

  const opcao = useMemo(() => {
    const formatarX = (v: number) => formatarValor(v, indicadorX)
    const formatarY = (v: number) => formatarValor(v, indicadorY)
    const serie = (nome: string, cor: string, dados: PontoDispersao[]) => ({
      name: nome,
      type: 'scatter',
      symbolSize: 9,
      itemStyle: { color: cor, borderColor: cores.superficie, borderWidth: 1.5 },
      emphasis: { scale: 1.6 },
      data: dados.map((p) => ({ value: [p.x, p.y], ponto: p })),
    })

    return {
      grid: { left: 8, right: 24, top: 40, bottom: 40, containLabel: true },
      legend: {
        top: 0,
        left: 0,
        textStyle: { color: cores.texto2, fontFamily: FONTE },
        itemWidth: 10,
        itemHeight: 10,
      },
      tooltip: {
        ...tooltipBase(cores),
        trigger: 'item',
        formatter: (p: { data: { ponto: PontoDispersao } }) => {
          const ponto = p.data.ponto
          return (
            tituloTooltip(ponto.nome) +
            linhaTooltip(indicadorY.nome, formatarY(ponto.y)) +
            linhaTooltip(`${indicadorX.nome}${ponto.estimado ? ' (estimado)' : ''}`, formatarX(ponto.x))
          )
        },
      },
      xAxis: {
        ...eixoValores(cores, (v) => `R$ ${formatarCompacto(v)}`),
        type: 'log',
        name: `${indicadorX.nome} (escala logarítmica)`,
        nameLocation: 'middle',
        nameGap: 28,
        nameTextStyle: { color: cores.texto2, fontFamily: FONTE },
        splitLine: { show: false },
      },
      yAxis: {
        ...eixoValores(cores, formatarY),
        scale: true,
      },
      series: [
        {
          ...serie(
            'Demais municípios',
            cores.contexto,
            pontos.filter((p) => !p.destacado),
          ),
          markLine: {
            silent: true,
            symbol: 'none',
            lineStyle: { color: cores.eixo, type: 'solid', width: 1 },
            label: { color: cores.texto2, fontFamily: FONTE, formatter: 'mediana', position: 'insideEndTop' },
            data: [{ xAxis: medianaX }, { yAxis: medianaY }],
          },
        },
        serie(
          rotuloDestaque,
          cores.series[0],
          pontos.filter((p) => p.destacado),
        ),
      ],
    }
  }, [pontos, indicadorX, indicadorY, medianaX, medianaY, rotuloDestaque, cores])

  const aoClicar = useCallback(
    (p: { data?: unknown }) => {
      const dado = p.data as { ponto?: PontoDispersao } | undefined
      if (dado?.ponto) aoClicarMunicipio(dado.ponto.codigo)
    },
    [aoClicarMunicipio],
  )

  return (
    <Grafico
      opcao={opcao}
      altura={310}
      descricao={`Dispersão de ${indicadorY.nome} contra ${indicadorX.nome} nos municípios de Pernambuco.`}
      aoClicar={aoClicar}
    />
  )
}
