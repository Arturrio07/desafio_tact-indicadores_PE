// Invólucro do ECharts usado por todos os gráficos: cria o gráfico, aplica a configuração quando ela muda,
// acompanha o tamanho do contêiner e libera tudo ao desmontar. Os gráficos só montam a configuração.

import { useEffect, useRef } from 'react'

import { echarts, type OpcaoGrafico } from './echarts'

interface Props {
  opcao: OpcaoGrafico
  /** altura em px; a largura acompanha o contêiner */
  altura: number
  /** descrição para leitores de tela (o gráfico é um canvas) */
  descricao: string
  aoClicar?: (params: { name?: string; data?: unknown }) => void
}

export function Grafico({ opcao, altura, descricao, aoClicar }: Props) {
  const elemento = useRef<HTMLDivElement>(null)
  const grafico = useRef<echarts.ECharts | null>(null)

  useEffect(() => {
    const instancia = echarts.init(elemento.current!)
    grafico.current = instancia
    const observador = new ResizeObserver(() => instancia.resize())
    observador.observe(elemento.current!)
    return () => {
      observador.disconnect()
      instancia.dispose()
      grafico.current = null
    }
  }, [])

  useEffect(() => {
    grafico.current?.setOption(opcao, { notMerge: true })
  }, [opcao])

  useEffect(() => {
    const instancia = grafico.current
    if (!instancia || !aoClicar) return
    instancia.on('click', aoClicar)
    return () => {
      instancia.off('click', aoClicar)
    }
  }, [aoClicar])

  return (
    <div ref={elemento} role="img" aria-label={descricao} style={{ height: altura }} className="w-full" />
  )
}
