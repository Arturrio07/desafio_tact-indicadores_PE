// Mapa coroplético dos municípios de PE: cor = valor do indicador (um só tom, do claro ao escuro).

import type { FeatureCollection } from 'geojson'
import { useCallback, useMemo } from 'react'

import type { Indicador, ItemRanking } from '../../api/tipos'
import { useCores } from '../../tema/cores'
import { formatarValor } from '../../utils/formato'
import { FONTE, linhaTooltip, tituloTooltip, tooltipBase } from './comum'
import { echarts } from './echarts'
import { Grafico } from './Grafico'

let malhaRegistrada = false

function registrarMalha(malha: FeatureCollection) {
  if (malhaRegistrada) return
  // O tipo do ECharts para GeoJSON é mais restrito que o padrão; a malha é um FeatureCollection válido.
  echarts.registerMap('PE', malha as unknown as Parameters<typeof echarts.registerMap>[1])
  malhaRegistrada = true
}

interface Props {
  malha: FeatureCollection
  itens: ItemRanking[]
  indicador: Indicador
  /** nome de todos os municípios, para o tooltip dos que não têm dado */
  nomes: Map<number, string>
  aoClicarMunicipio: (codigo: number) => void
}

export function MapaCoropletico({ malha, itens, indicador, nomes, aoClicarMunicipio }: Props) {
  const cores = useCores()
  registrarMalha(malha)

  const opcao = useMemo(() => {
    const porCodigo = new Map(itens.map((item) => [String(item.municipio.codigo_ibge), item]))
    const valores = itens.map((item) => item.valor)
    const formatar = (v: number) => formatarValor(v, indicador)

    return {
      tooltip: {
        ...tooltipBase(cores),
        trigger: 'item',
        formatter: (p: { name: string }) => {
          const item = porCodigo.get(p.name)
          const nome = item?.municipio.nome ?? nomes.get(Number(p.name)) ?? p.name
          if (!item) return tituloTooltip(nome) + linhaTooltip('', 'Sem dado neste recorte')
          const posicao = `${item.posicao}º de ${itens.length}`
          return (
            tituloTooltip(nome) +
            linhaTooltip(item.estimado ? '(estimado)' : '', formatar(item.valor)) +
            linhaTooltip('', posicao)
          )
        },
      },
      visualMap: {
        type: 'continuous',
        min: Math.min(...valores),
        max: Math.max(...valores),
        inRange: { color: cores.escala },
        orient: 'horizontal',
        left: 'center',
        bottom: 0,
        itemWidth: 12,
        itemHeight: 200,
        text: [formatar(Math.max(...valores)), formatar(Math.min(...valores))],
        textStyle: { color: cores.texto2, fontFamily: FONTE },
        calculable: false,
      },
      series: [
        {
          type: 'map',
          map: 'PE',
          nameProperty: 'codarea',
          // latitude ~8°S: proporção quase 1:1 entre longitude e latitude
          aspectScale: 0.99,
          // PE é largo e baixo: o mapa ocupa a largura do cartão, com espaço embaixo para a legenda de cores
          left: 0,
          right: 0,
          top: 8,
          bottom: 48,
          selectedMode: false,
          itemStyle: { areaColor: cores.semDado, borderColor: cores.superficie, borderWidth: 0.6 },
          emphasis: {
            label: { show: false },
            itemStyle: { areaColor: undefined, borderColor: cores.texto, borderWidth: 1.5 },
          },
          data: itens.map((item) => ({ name: String(item.municipio.codigo_ibge), value: item.valor })),
        },
      ],
    }
  }, [itens, indicador, cores, nomes])

  const aoClicar = useCallback(
    (p: { name?: string }) => {
      if (p.name) aoClicarMunicipio(Number(p.name))
    },
    [aoClicarMunicipio],
  )

  return (
    <Grafico
      opcao={opcao}
      altura={290}
      descricao={`Mapa de ${indicador.nome} por município de Pernambuco. Os valores estão na tabela de ranking.`}
      aoClicar={aoClicar}
    />
  )
}
