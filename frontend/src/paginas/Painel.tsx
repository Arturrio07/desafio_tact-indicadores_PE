// Página principal: filtros, destaques, mapa, explicação do indicador, regiões, ranking e a análise
// educação × riqueza. Todos os blocos leem os mesmos filtros (da URL), então os números sempre batem.

import { useCallback, useMemo } from 'react'
import { useNavigate } from 'react-router'

import { useAgregados, useIndicadores, useMalha, useMunicipios, useRanking } from '../api/consultas'
import type { Indicador } from '../api/tipos'
import { AnaliseRiqueza } from '../componentes/AnaliseRiqueza'
import { BarraFiltros } from '../componentes/BarraFiltros'
import { Cartao } from '../componentes/Cartao'
import { CartaoIndicador } from '../componentes/CartaoIndicador'
import { Destaques } from '../componentes/Destaques'
import { Carregando, Falha, SemDados } from '../componentes/Estado'
import { GraficoRegioes } from '../componentes/graficos/GraficoRegioes'
import { MapaCoropletico } from '../componentes/graficos/MapaCoropletico'
import { TabelaRanking } from '../componentes/TabelaRanking'
import { type Filtros, type Pedido, recorteDe, useFiltrosDaUrl } from '../filtros'
import { descreverRecorte } from '../utils/formato'

export function Painel() {
  const indicadores = useIndicadores()
  const { filtros, alterar } = useFiltrosDaUrl(indicadores.data)

  if (indicadores.isPending) return <Carregando altura={400} />
  if (indicadores.isError) return <Falha erro={indicadores.error} />
  if (!filtros) return <SemDados texto="Nenhum dado carregado. Rode o ETL: python manage.py ingest" />

  return <PainelDoRecorte indicadores={indicadores.data} filtros={filtros} alterar={alterar} />
}

interface Props {
  indicadores: Indicador[]
  filtros: Filtros
  alterar: (mudanca: Pedido) => void
}

function PainelDoRecorte({ indicadores, filtros, alterar }: Props) {
  const navegar = useNavigate()
  const recorte = recorteDe(filtros)
  const ranking = useRanking(recorte, filtros.ano)
  const estado = useAgregados(recorte, 'uf', filtros.ano)
  const regioes = useAgregados(recorte, 'mesorregiao', filtros.ano)
  const malha = useMalha()
  const municipios = useMunicipios()

  const nomes = useMemo(
    () => new Map((municipios.data ?? []).map((m) => [m.codigo_ibge, m.nome])),
    [municipios.data],
  )
  const abrirMunicipio = useCallback((codigo: number) => navegar(`/municipios/${codigo}`), [navegar])

  const { indicador } = filtros
  const itens = ranking.data?.resultados ?? []
  const estimados = itens.filter((i) => i.estimado).length
  const recorteTexto = descreverRecorte(filtros.etapa, filtros.rede)
  const contexto = [recorteTexto, filtros.ano].filter(Boolean).join(' · ')

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">Municípios de Pernambuco</h1>
        <p className="mt-1 max-w-3xl text-sm text-texto-2">
          O desempenho escolar depende da riqueza do município? Escolha um indicador para ver o mapa, o
          ranking e, nos indicadores de educação, a comparação com o PIB per capita.
        </p>
      </div>

      <BarraFiltros indicadores={indicadores} filtros={filtros} alterar={alterar} />

      {ranking.isError && <Falha erro={ranking.error} />}

      {ranking.data && (
        <Destaques
          indicador={indicador}
          ranking={itens}
          estado={estado.data?.resultados[0]}
          totalMunicipios={municipios.data?.length ?? 185}
        />
      )}

      {/*
        Duas colunas de alturas parecidas, para não sobrar espaço vazio:
        esquerda = mapa + mesorregiões; direita = como é calculado + ranking.
      */}
      <div className="grid items-start gap-5 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          <Cartao
            titulo={`${indicador.nome} por município`}
            subtitulo={`${contexto}. Clique num município para ver os detalhes.`}
            atualizando={ranking.isPlaceholderData}
          >
            {malha.isError && <Falha erro={malha.error} />}
            {malha.data && ranking.data ? (
              <>
                <MapaCoropletico
                  malha={malha.data}
                  itens={itens}
                  indicador={indicador}
                  nomes={nomes}
                  aoClicarMunicipio={abrirMunicipio}
                />
                <p className="mt-1 text-xs text-texto-2">
                  Cinza: sem dado neste recorte. Fernando de Noronha aparece ampliado e deslocado para perto
                  do litoral (fica a ~350 km da costa).
                </p>
              </>
            ) : (
              !malha.isError && <Carregando altura={340} />
            )}
          </Cartao>

          <Cartao
            titulo="Por mesorregião"
            subtitulo={regioes.data?.descricao_metodo}
            atualizando={regioes.isPlaceholderData}
          >
            {regioes.isError && <Falha erro={regioes.error} />}
            {regioes.data ? (
              <GraficoRegioes regioes={regioes.data.resultados} indicador={indicador} />
            ) : (
              !regioes.isError && <Carregando />
            )}
          </Cartao>
        </div>

        <div className="space-y-5">
          <CartaoIndicador indicador={indicador} estimados={estimados} />
          <Cartao
            titulo="Ranking"
            subtitulo={
              indicador.maior_melhor === null
                ? 'Ordenado do maior para o menor valor.'
                : `Melhores primeiro (${indicador.maior_melhor ? 'maior' : 'menor'} é melhor).`
            }
            atualizando={ranking.isPlaceholderData}
          >
            {ranking.data ? <TabelaRanking itens={itens} indicador={indicador} compacta /> : <Carregando />}
          </Cartao>
        </div>
      </div>

      {indicador.categoria === 'educacao' && ranking.data && (
        <AnaliseRiqueza filtros={filtros} indicadores={indicadores} ranking={itens} />
      )}
    </div>
  )
}
