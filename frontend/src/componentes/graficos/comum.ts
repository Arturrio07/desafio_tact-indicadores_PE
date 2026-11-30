// Peças de configuração repetidas entre os gráficos: tooltip, eixos e linhas do tooltip.

import type { Cores } from '../../tema/cores'
import { escaparHtml } from '../../utils/formato'

export const FONTE = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'

export function tooltipBase(cores: Cores) {
  return {
    backgroundColor: cores.superficie,
    borderColor: cores.eixo,
    borderWidth: 1,
    padding: [8, 10],
    textStyle: { color: cores.texto, fontFamily: FONTE, fontSize: 12 },
    extraCssText: 'box-shadow: 0 4px 12px rgba(0,0,0,0.12); border-radius: 6px;',
  }
}

/** Eixo de valores com grade discreta (linha contínua fina, nunca tracejada). */
export function eixoValores(cores: Cores, formatar: (v: number) => string) {
  return {
    type: 'value' as const,
    axisLabel: { color: cores.texto2, fontFamily: FONTE, formatter: formatar },
    splitLine: { lineStyle: { color: cores.grade, width: 1 } },
    axisLine: { show: false },
    axisTick: { show: false },
  }
}

export function eixoCategorias(cores: Cores) {
  return {
    axisLabel: { color: cores.texto2, fontFamily: FONTE },
    axisLine: { lineStyle: { color: cores.eixo } },
    axisTick: { show: false },
  }
}

/** Título do tooltip (nome do município ou da região); o texto vem da API e é escapado. */
export function tituloTooltip(texto: string): string {
  return `<div style="font-weight:600;margin-bottom:4px">${escaparHtml(texto)}</div>`
}

/** Uma linha do tooltip: o valor em destaque e o rótulo em segundo plano. Marca opcional em traço colorido. */
export function linhaTooltip(rotulo: string, valor: string, cor?: string): string {
  const marca = cor
    ? `<span style="display:inline-block;width:10px;height:2px;background:${cor};margin-right:6px;vertical-align:middle"></span>`
    : ''
  return `<div>${marca}<b>${escaparHtml(valor)}</b> <span style="opacity:.7">${escaparHtml(rotulo)}</span></div>`
}
