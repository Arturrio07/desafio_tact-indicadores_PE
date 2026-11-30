// Agregado por região em barras horizontais ordenadas, todas na mesma cor (as regiões não têm ordem própria).

import { useMemo } from 'react'

import type { Agregado, Indicador } from '../../api/tipos'
import { useCores } from '../../tema/cores'
import { formatarValor } from '../../utils/formato'
import { eixoCategorias, eixoValores, FONTE, linhaTooltip, tituloTooltip, tooltipBase } from './comum'
import { Grafico } from './Grafico'

interface Props {
  regioes: Agregado[]
  indicador: Indicador
}

const ALTURA_BARRA = 40

export function GraficoRegioes({ regioes, indicador }: Props) {
  const cores = useCores()

  const opcao = useMemo(() => {
    // de baixo para cima no eixo: o maior valor fica no topo
    const ordenadas = [...regioes].sort((a, b) => a.valor - b.valor)
    const formatar = (v: number) => formatarValor(v, indicador)
    const media = indicador.agregacao === 'MEDIA'

    return {
      grid: { left: 8, right: 72, top: 8, bottom: 8, containLabel: true },
      tooltip: {
        ...tooltipBase(cores),
        trigger: 'item',
        formatter: (p: { dataIndex: number }) => {
          const r = ordenadas[p.dataIndex]
          return (
            tituloTooltip(r.nome) +
            linhaTooltip(media ? 'média dos municípios' : 'soma dos municípios', formatar(r.valor)) +
            (media
              ? linhaTooltip('menor e maior município', `${formatar(r.minimo)} a ${formatar(r.maximo)}`)
              : '') +
            linhaTooltip('municípios com dado', `${r.municipios_com_dado} de ${r.municipios_total}`) +
            (r.estimados ? linhaTooltip('valores estimados', String(r.estimados)) : '')
          )
        },
      },
      // o valor já está escrito na ponta de cada barra: o eixo fica só com a grade
      xAxis: { ...eixoValores(cores, formatar), axisLabel: { show: false } },
      yAxis: {
        type: 'category',
        data: ordenadas.map((r) => r.nome.replace(' Pernambucano', '').replace(' Pernambucana', '')),
        ...eixoCategorias(cores),
      },
      series: [
        {
          type: 'bar',
          data: ordenadas.map((r) => r.valor),
          barMaxWidth: 22,
          itemStyle: { color: cores.series[0], borderRadius: [0, 4, 4, 0] },
          emphasis: { itemStyle: { opacity: 0.85 } },
          label: {
            show: true,
            position: 'right',
            color: cores.texto,
            fontFamily: FONTE,
            formatter: (p: { value: number }) => formatar(p.value),
          },
        },
      ],
    }
  }, [regioes, indicador, cores])

  return (
    <Grafico
      opcao={opcao}
      altura={regioes.length * ALTURA_BARRA + 24}
      descricao={`${indicador.nome} por região: ${regioes
        .map((r) => `${r.nome} ${formatarValor(r.valor, indicador)}`)
        .join('; ')}`}
    />
  )
}
