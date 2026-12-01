// Filtros do dashboard (indicador, etapa, rede e ano), guardados na URL: um link copiado abre a mesma visão.
// A regra de qual combinação é válida fica em `resolverFiltros`, uma função pura testada à parte.

import { useSearchParams } from 'react-router'

import type { Recorte } from './api/consultas'
import type { Etapa, Indicador, Rede } from './api/tipos'

const ORDEM_ETAPA: Etapa[] = ['AI', 'AF', 'EM', 'GERAL']
// A rede pública vem primeiro porque é o padrão: é a única comum a todos os indicadores do INEP.
const ORDEM_REDE: Rede[] = ['PUBLICA', 'MUNICIPAL', 'ESTADUAL', 'FEDERAL', 'PRIVADA', 'TOTAL']

export const INDICADOR_PADRAO = 'ideb'

export interface Pedido {
  indicador?: string | null
  etapa?: string | null
  rede?: string | null
  ano?: string | number | null
}

export interface Filtros {
  indicador: Indicador
  etapa: Etapa
  rede: Rede
  ano: number
  /** o que cada controle pode oferecer, dado o que já foi escolhido antes dele */
  opcoes: { etapas: Etapa[]; redes: Rede[]; anos: number[] }
}

/** O indicador já tem algum valor no banco (durante a primeira carga, ou se um download falhou, pode não ter). */
export function temDados(indicador: Indicador): boolean {
  return indicador.recortes.length > 0
}

/**
 * Transforma o que veio da URL numa combinação que tem dados. Cada escolha inválida, ausente ou sem dados cai
 * no padrão: IDEB, a primeira etapa, a rede pública e o último ano. Devolve null se nenhum indicador tem dados.
 */
export function resolverFiltros(indicadores: Indicador[], pedido: Pedido): Filtros | null {
  const comDados = indicadores.filter(temDados)
  const indicador =
    comDados.find((i) => i.codigo === pedido.indicador) ??
    comDados.find((i) => i.codigo === INDICADOR_PADRAO) ??
    comDados[0]
  if (!indicador) return null

  const etapas = ORDEM_ETAPA.filter((e) => indicador.recortes.some((r) => r.etapa === e))
  const etapa = etapas.find((e) => e === pedido.etapa) ?? etapas[0]

  const recortesDaEtapa = indicador.recortes.filter((r) => r.etapa === etapa)
  const redes = ORDEM_REDE.filter((rede) => recortesDaEtapa.some((r) => r.rede === rede))
  const rede = redes.find((r) => r === pedido.rede) ?? redes[0]

  const anos = recortesDaEtapa.find((r) => r.rede === rede)!.anos
  const anoPedido = Number(pedido.ano)
  const ano = anos.includes(anoPedido) ? anoPedido : anos[anos.length - 1]

  return { indicador, etapa, rede, ano, opcoes: { etapas, redes, anos } }
}

export function recorteDe(filtros: Filtros | null): Recorte | null {
  if (!filtros) return null
  return { indicador: filtros.indicador.codigo, etapa: filtros.etapa, rede: filtros.rede }
}

/** Ano disponível mais próximo do pedido, sem passar dele (ex.: PIB de 2023 para o IDEB de 2025). */
export function anoMaisProximo(anos: number[], alvo: number): number | null {
  if (anos.length === 0) return null
  const anteriores = anos.filter((a) => a <= alvo)
  return anteriores.length ? Math.max(...anteriores) : Math.min(...anos)
}

/** Lê e grava os filtros na URL. Trocar o indicador limpa etapa, rede e ano, que dependem dele. */
export function useFiltrosDaUrl(indicadores: Indicador[] | undefined) {
  const [params, setParams] = useSearchParams()
  const filtros = indicadores
    ? resolverFiltros(indicadores, {
        indicador: params.get('indicador'),
        etapa: params.get('etapa'),
        rede: params.get('rede'),
        ano: params.get('ano'),
      })
    : null

  function alterar(mudanca: Pedido) {
    const atual = Object.fromEntries(params)
    const proximo = 'indicador' in mudanca ? { indicador: mudanca.indicador } : { ...atual, ...mudanca }
    const limpo = Object.entries(proximo).filter(([, v]) => v !== null && v !== undefined && v !== '')
    setParams(Object.fromEntries(limpo.map(([k, v]) => [k, String(v)])), { replace: true })
  }

  return { filtros, alterar }
}
