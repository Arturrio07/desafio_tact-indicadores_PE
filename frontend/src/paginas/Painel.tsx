// Página principal: filtros, destaques, mapa, explicação do indicador, regiões, ranking e a análise
// educação × riqueza. Todos os blocos leem os mesmos filtros (da URL), então os números sempre batem.

import { useCallback, useMemo } from 'react'
import { useNavigate } from 'react-router'

import { useAgregados, useIndicadores, useMalha, useMunicipios, useRanking } from '../api/consultas'
import type { Indicador } from '../api/tipos'
import { AnaliseRiqueza } from '../componentes/AnaliseRiqueza'
import { BarraFiltros } from '../componentes/BarraFiltros'
import { Caixa, Cartao } from '../componentes/Cartao'
import { CartaoIndicador } from '../componentes/CartaoIndicador'
import { Destaques } from '../componentes/Destaques'
import { CargaEmAndamento, Carregando, Falha } from '../componentes/Estado'
import { GraficoRegioes } from '../componentes/graficos/GraficoRegioes'
import { MapaCoropletico } from '../componentes/graficos/MapaCoropletico'
import { Pagina } from '../componentes/Pagina'
import { TabelaRanking } from '../componentes/TabelaRanking'
import { type Filtros, type Pedido, recorteDe, useFiltrosDaUrl } from '../filtros'
import { descreverRecorte } from '../utils/formato'

const TITULO = 'Municípios de Pernambuco'
const SUBTITULO = 'O desempenho escolar depende da riqueza do município?'

export function Painel() {
  const indicadores = useIndicadores()
  const { filtros, alterar } = useFiltrosDaUrl(indicadores.data)

  if (!indicadores.isSuccess || !filtros) {
    return (
      <Pagina titulo={TITULO} subtitulo={SUBTITULO}>
        <Caixa>
          {indicadores.isPending && <Carregando altura={400} />}
          {indicadores.isError && <Falha erro={indicadores.error} />}
          {indicadores.isSuccess && <CargaEmAndamento />}
        </Caixa>
      </Pagina>
    )
  }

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
  // série de PE (todos os anos): o valor do ano, a variação e a tendência do cartão de destaque
  const serieEstado = useAgregados(recorte, 'uf')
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
    <Pagina
      titulo={TITULO}
      subtitulo={SUBTITULO}
      controles={<BarraFiltros indicadores={indicadores} filtros={filtros} alterar={alterar} />}
    >
      {ranking.isError && <Falha erro={ranking.error} />}

      {ranking.data && (
        <Destaques
          indicador={indicador}
          ano={filtros.ano}
          ranking={itens}
          serieEstado={serieEstado.data?.resultados ?? []}
          totalMunicipios={municipios.data?.length ?? 185}
        />
      )}

      {/*
        Mesma disposição da primeira versão: à esquerda o mapa e as regiões; à direita o ranking e como o número
        é calculado. Embaixo, nos indicadores de educação, a análise com o PIB per capita.
      */}
      <div className="grid items-start gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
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
                  Cinza: sem dado. Fernando de Noronha aparece ampliado e perto do litoral (fica a ~350 km da
                  costa).
                </p>
              </>
            ) : (
              !malha.isError && <Carregando altura={290} />
            )}
          </Cartao>

          <Cartao
            titulo="Por mesorregião"
            // a descrição completa do método vem da API: aparece ao passar o mouse e na página Metodologia
            subtitulo={
              <span title={regioes.data?.descricao_metodo}>
                {indicador.agregacao === 'SOMA'
                  ? 'Soma dos municípios.'
                  : 'Média simples dos municípios; não é o valor oficial da região.'}
              </span>
            }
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

        <div className="space-y-4">
          <Cartao
            titulo="Ranking"
            subtitulo={
              indicador.maior_melhor === null
                ? 'Do maior para o menor valor.'
                : `Melhores primeiro (${indicador.maior_melhor ? 'maior' : 'menor'} é melhor).`
            }
            atualizando={ranking.isPlaceholderData}
          >
            {ranking.data ? <TabelaRanking itens={itens} indicador={indicador} compacta /> : <Carregando />}
          </Cartao>
          <CartaoIndicador indicador={indicador} estimados={estimados} />
        </div>
      </div>

      {indicador.categoria === 'educacao' && ranking.data && (
        <AnaliseRiqueza filtros={filtros} indicadores={indicadores} ranking={itens} />
      )}
    </Pagina>
  )
}
