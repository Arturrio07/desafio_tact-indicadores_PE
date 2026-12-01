// Uma função por rota da API, cada uma com o seu hook do TanStack Query (cache, carregamento e erro).
// Os dados só mudam quando o ETL roda, então o cache é longo e a troca de filtro mantém a tela anterior
// visível (placeholderData) em vez de piscar um "carregando".

import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query'
import type { FeatureCollection } from 'geojson'
import { useEffect, useRef } from 'react'

import { temDados } from '../filtros'
import { cliente } from './cliente'
import type {
  Etapa,
  Indicador,
  Municipio,
  MunicipioDetalhe,
  Nivel,
  Pagina,
  Rede,
  RespostaAgregados,
  RespostaRanking,
  RespostaSerie,
} from './tipos'

const CINCO_MINUTOS = 5 * 60 * 1000
const DEZ_SEGUNDOS = 10 * 1000

export interface Recorte {
  indicador: string
  etapa: Etapa
  rede: Rede
}

async function buscar<T>(caminho: string, params?: object): Promise<T> {
  const resposta = await cliente.get<T>(caminho, { params })
  return resposta.data
}

/** Algum indicador ainda sem dados: a carga está em andamento (ou um download falhou). */
function cargaIncompleta(indicadores: Indicador[] | undefined): boolean {
  return !indicadores || !indicadores.every(temDados)
}

/**
 * Catálogo de indicadores, com os recortes e anos que têm dados.
 *
 * Logo depois do `docker compose up`, o ETL ainda está carregando: enquanto faltar algum indicador, a lista é
 * pedida de novo a cada 10 segundos. Quando ela muda, os demais dados (ranking, agregados...) também podem ter
 * mudado, então são marcados como desatualizados e buscados de novo.
 */
export function useIndicadores() {
  const consulta = useQuery({
    queryKey: ['indicadores'],
    queryFn: () => buscar<Indicador[]>('/indicadores/'),
    staleTime: Infinity,
    refetchInterval: (query) => (cargaIncompleta(query.state.data) ? DEZ_SEGUNDOS : false),
  })

  const queryClient = useQueryClient()
  const anterior = useRef(consulta.data)
  useEffect(() => {
    // o TanStack Query mantém a mesma referência quando a resposta não muda: só entra aqui se algo mudou
    if (anterior.current && anterior.current !== consulta.data) {
      void queryClient.invalidateQueries({
        predicate: (q) => !['indicadores', 'malha'].includes(String(q.queryKey[0])),
      })
    }
    anterior.current = consulta.data
  }, [consulta.data, queryClient])

  return consulta
}

/** Todos os municípios de PE (185, cabem numa página). */
export function useMunicipios() {
  return useQuery({
    queryKey: ['municipios'],
    queryFn: () => buscar<Pagina<Municipio>>('/municipios/', { tamanho: 500 }).then((p) => p.results),
    staleTime: Infinity,
  })
}

export function useMunicipio(codigo: number) {
  return useQuery({
    queryKey: ['municipio', codigo],
    queryFn: () => buscar<MunicipioDetalhe>(`/municipios/${codigo}/`),
    staleTime: CINCO_MINUTOS,
  })
}

/** Ranking completo (todos os municípios com dado): alimenta o mapa, a tabela, os destaques e a dispersão. */
export function useRanking(recorte: Recorte | null, ano: number | null) {
  return useQuery({
    queryKey: ['ranking', recorte, ano],
    queryFn: () => buscar<RespostaRanking>('/ranking/', { ...recorte, ano, limite: 500 }),
    enabled: recorte !== null && ano !== null,
    staleTime: CINCO_MINUTOS,
    placeholderData: keepPreviousData,
  })
}

/** Agregados por região. Sem `ano`, a série de todos os anos. */
export function useAgregados(recorte: Recorte | null, nivel: Nivel, ano?: number | null) {
  return useQuery({
    queryKey: ['agregados', recorte, nivel, ano ?? null],
    queryFn: () => buscar<RespostaAgregados>('/agregados/', { ...recorte, nivel, ano: ano ?? undefined }),
    enabled: recorte !== null,
    staleTime: CINCO_MINUTOS,
    placeholderData: keepPreviousData,
  })
}

export function useSerie(recorte: Recorte | null, municipio: number) {
  return useQuery({
    queryKey: ['serie', recorte, municipio],
    queryFn: () =>
      buscar<RespostaSerie>(`/indicadores/${recorte!.indicador}/serie/`, {
        municipio,
        etapa: recorte!.etapa,
        rede: recorte!.rede,
      }),
    enabled: recorte !== null,
    staleTime: CINCO_MINUTOS,
    placeholderData: keepPreviousData,
  })
}

/** Malha municipal simplificada, servida como arquivo estático (gerada por scripts/preparar-malha.mjs). */
export function useMalha() {
  return useQuery({
    queryKey: ['malha'],
    queryFn: async () => {
      const resposta = await fetch('/malha-pe.json')
      if (!resposta.ok) throw new Error('malha do mapa indisponível')
      return (await resposta.json()) as FeatureCollection
    },
    staleTime: Infinity,
  })
}
