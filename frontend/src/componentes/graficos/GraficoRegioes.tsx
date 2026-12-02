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

const ALTURA_BARRA = 30

/** Nome curto para o eixo, que fica estreito ao lado do ranking; o nome completo aparece no tooltip. */
function nomeCurto(nome: string): string {
  return nome.replace(' Pernambucano', '').replace(' Pernambucana', '').replace(' de Recife', '')
}

export function GraficoRegioes({ regioes, indicador }: Props) {
  const cores = useCores()

  const opcao = useMemo(() => {
    // de baixo para cima no eixo: o maior valor fica no topo
    const ordenadas = [...regioes].sort((a, b) => a.valor - b.valor)
    const formatar = (v: number) => formatarValor(v, indicador)
    const media = indicador.agregacao === 'MEDIA'

    return {
      // à direita, espaço para o valor escrito na ponta da barra (as somas da população são números longos)
      grid: { left: 8, right: media ? 40 : 80, top: 8, bottom: 8, containLabel: true },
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
        data: ordenadas.map((r) => nomeCurto(r.nome)),
        ...eixoCategorias(cores),
      },
      series: [
        {
          type: 'bar',
          data: ordenadas.map((r) => r.valor),
          barMaxWidth: 26,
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
