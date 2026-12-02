// A pergunta central do projeto (DECISOES.md, seção 1): o desempenho escolar depende da riqueza do município?
// Cruza o indicador educacional escolhido com o PIB per capita, mede a correlação de Spearman e destaca
// quem "faz mais com menos": PIB per capita abaixo da mediana e resultado melhor que a mediana.

import { Link, useNavigate } from 'react-router'

import { useRanking } from '../api/consultas'
import type { Indicador, ItemRanking } from '../api/tipos'
import { anoMaisProximo, type Filtros } from '../filtros'
import { descreverCorrelacao, mediana, spearman } from '../utils/estatistica'
import { formatarValor, nomeNaFrase } from '../utils/formato'
import { Cartao } from './Cartao'
import { Carregando, Falha, SemDados } from './Estado'
import { GraficoDispersao, type PontoDispersao } from './graficos/GraficoDispersao'

const PIB = 'pib_per_capita'
const QUANTIDADE_EXEMPLOS = 5

interface Props {
  filtros: Filtros
  indicadores: Indicador[]
  /** ranking completo do indicador educacional no recorte e ano escolhidos */
  ranking: ItemRanking[]
}

export function AnaliseRiqueza({ filtros, indicadores, ranking }: Props) {
  const navegar = useNavigate()
  const pib = indicadores.find((i) => i.codigo === PIB)!
  const anoPib = anoMaisProximo(pib.recortes[0]?.anos ?? [], filtros.ano)
  const rankingPib = useRanking({ indicador: PIB, etapa: 'GERAL', rede: 'TOTAL' }, anoPib)

  const indicador = filtros.indicador
  const titulo = `${indicador.nome} × PIB per capita`

  // sem PIB carregado (carga em andamento ou download do IBGE que falhou), a consulta nem é feita
  if (anoPib === null) {
    return (
      <Cartao className="h-full" titulo={titulo}>
        <SemDados texto="O PIB per capita ainda não foi carregado; a comparação aparece quando ele chegar." />
      </Cartao>
    )
  }
  if (rankingPib.isPending) {
    return (
      <Cartao className="h-full" titulo={titulo}>
        <Carregando altura={380} />
      </Cartao>
    )
  }
  if (rankingPib.isError) {
    return (
      <Cartao className="h-full" titulo={titulo}>
        <Falha erro={rankingPib.error} />
      </Cartao>
    )
  }

  const pibPorMunicipio = new Map(rankingPib.data.resultados.map((p) => [p.municipio.codigo_ibge, p]))
  const pares = ranking.flatMap((item) => {
    const pibDoMunicipio = pibPorMunicipio.get(item.municipio.codigo_ibge)
    return pibDoMunicipio ? [{ item, pib: pibDoMunicipio }] : []
  })
  if (pares.length < 3) {
    return (
      <Cartao className="h-full" titulo={titulo}>
        <SemDados />
      </Cartao>
    )
  }

  const xs = pares.map((p) => p.pib.valor)
  const ys = pares.map((p) => p.item.valor)
  const rho = spearman(xs, ys)
  const medianaX = mediana(xs)
  const medianaY = mediana(ys)
  const melhorQueMediana = (y: number) => (indicador.maior_melhor === false ? y < medianaY : y > medianaY)

  const pontos: PontoDispersao[] = pares.map(({ item, pib: p }) => ({
    codigo: item.municipio.codigo_ibge,
    nome: item.municipio.nome,
    x: p.valor,
    y: item.valor,
    destacado: p.valor < medianaX && melhorQueMediana(item.valor),
    estimado: p.estimado,
  }))
  const destacados = pontos.filter((p) => p.destacado)
  // `ranking` vem com os melhores primeiro, e `pontos` segue essa ordem: os primeiros são os melhores exemplos
  const exemplos = destacados.slice(0, QUANTIDADE_EXEMPLOS)
  const rhoTexto = rho.toLocaleString('pt-BR', { maximumFractionDigits: 2, minimumFractionDigits: 2 })

  return (
    <Cartao
      className="h-full"
      titulo={titulo}
      subtitulo={`${indicador.nome} em ${filtros.ano}; PIB per capita de ${anoPib}${
        anoPib !== filtros.ano ? ', o último publicado até esse ano' : ''
      }. Clique num ponto para abrir o município.`}
      atualizando={rankingPib.isPlaceholderData}
    >
      {/* gráfico (com a ressalva embaixo) à esquerda; a leitura dos números ao lado, na mesma altura */}
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <GraficoDispersao
            pontos={pontos}
            indicadorX={pib}
            indicadorY={indicador}
            medianaX={medianaX}
            medianaY={medianaY}
            rotuloDestaque="Fazem mais com menos"
            aoClicarMunicipio={(codigo) => navegar(`/municipios/${codigo}`)}
          />
          <p className="mt-1 text-xs text-texto-2">
            PIB per capita mede a produção do município, não a renda das famílias: polos industriais (Ipojuca,
            Goiana) aparecem muito à direita sem que a população seja mais rica. Por isso a correlação usada é
            a de Spearman, que compara posições e não se deixa levar por esses extremos.
          </p>
        </div>

        <div className="space-y-3 text-[13px]">
          <div className="rounded-lg bg-destaque-suave p-3">
            <p className="text-xs font-medium text-destaque">Correlação de Spearman</p>
            <p className="mt-1">
              <span className="text-xl font-semibold">ρ = {rhoTexto}</span> · {descreverCorrelacao(rho)} entre
              PIB per capita e {nomeNaFrase(indicador.nome)} em {pares.length} municípios.{' '}
              {lerSentido(rho, indicador)}
            </p>
          </div>

          <div className="rounded-lg bg-destaque-suave p-3">
            <p className="text-xs font-medium text-destaque">Fazem mais com menos</p>
            <p className="mt-1">
              <span className="text-xl font-semibold">{destacados.length}</span> municípios com PIB per capita
              abaixo da mediana e resultado melhor que a mediana.
            </p>
            {exemplos.length > 0 && (
              <>
                <p className="mt-2 text-xs text-texto-2">Melhores resultados entre eles:</p>
                <ol className="mt-1 space-y-0.5">
                  {exemplos.map((ponto) => (
                    <li key={ponto.codigo} className="flex justify-between gap-2">
                      <Link to={`/municipios/${ponto.codigo}`} className="underline hover:text-destaque">
                        {ponto.nome}
                      </Link>
                      <span className="numeros-tabulares">{formatarValor(ponto.y, indicador)}</span>
                    </li>
                  ))}
                </ol>
              </>
            )}
          </div>
        </div>
      </div>
    </Cartao>
  )
}

/**
 * O sinal de ρ diz para que lado o indicador anda quando o PIB per capita sobe; se isso é bom ou ruim depende
 * do indicador (no abandono, subir é piorar). Sem frase quando a relação é desprezível.
 */
function lerSentido(rho: number, indicador: Indicador): string {
  if (Number.isNaN(rho) || Math.abs(rho) < 0.1) return ''
  const sobe = rho > 0
  const sentido = `Municípios com PIB per capita maior tendem a ter ${nomeNaFrase(indicador.nome)} ${sobe ? 'maior' : 'menor'}`
  if (indicador.maior_melhor === null) return `${sentido}.`
  const melhor = sobe === indicador.maior_melhor
  return `${sentido}, ou seja, ${melhor ? 'melhor' : 'pior'}.`
}
