// Página de um município: dados gerais, resumo dos indicadores e a evolução no tempo comparada com a média
// da mesorregião e a de Pernambuco.

import { Link, useParams } from 'react-router'

import { useAgregados, useIndicadores, useMunicipio, useSerie } from '../api/consultas'
import type { Agregado, Indicador, MunicipioDetalhe, ValorRecente } from '../api/tipos'
import { BarraFiltros } from '../componentes/BarraFiltros'
import { Caixa, Cartao, SeloEstimado } from '../componentes/Cartao'
import { CartaoIndicador } from '../componentes/CartaoIndicador'
import { Carregando, Falha, SemDados } from '../componentes/Estado'
import { GraficoSerie, type SerieTemporal } from '../componentes/graficos/GraficoSerie'
import { Pagina } from '../componentes/Pagina'
import { type Filtros, recorteDe, useFiltrosDaUrl } from '../filtros'
import { descreverRecorte, formatarValor } from '../utils/formato'

export function Municipio() {
  const codigo = Number(useParams().codigo)
  const municipio = useMunicipio(codigo)
  const indicadores = useIndicadores()
  const { filtros, alterar } = useFiltrosDaUrl(indicadores.data)

  if (!municipio.isSuccess || !indicadores.isSuccess) {
    return (
      <Pagina titulo="Município" antes={<Voltar />}>
        <Caixa>
          {(municipio.isPending || indicadores.isPending) && <Carregando altura={400} />}
          {municipio.isError && <Falha erro={municipio.error} />}
          {indicadores.isError && <Falha erro={indicadores.error} />}
        </Caixa>
      </Pagina>
    )
  }

  const dados = municipio.data
  // população e PIB per capita (sem recorte) ficam no cabeçalho; os de educação, na tabela de resumo
  const gerais = indicadores.data.filter((i) => i.categoria !== 'educacao')
  const educacao = indicadores.data.filter((i) => i.categoria === 'educacao')

  return (
    <Pagina
      titulo={dados.nome}
      antes={<Voltar />}
      subtitulo={`${dados.mesorregiao.nome} · microrregião ${dados.microrregiao.nome} · código IBGE ${dados.codigo_ibge}`}
      controles={
        filtros && (
          <BarraFiltros indicadores={indicadores.data} filtros={filtros} alterar={alterar} comAno={false} />
        )
      }
    >
      <div className="grid gap-4 sm:grid-cols-3">
        {dados.area_km2 !== null && (
          <DadoGeral rotulo="Área" valor={`${dados.area_km2.toLocaleString('pt-BR')} km²`} />
        )}
        {gerais.map((indicador) => {
          const valor = dados.ultimos_valores.find((v) => v.indicador === indicador.codigo)
          if (!valor) return null
          return (
            <DadoGeral
              key={indicador.codigo}
              rotulo={`${indicador.nome} (${valor.ano})`}
              valor={formatarValor(valor.valor, indicador)}
              estimado={valor.estimado}
              aoClicar={() => alterar({ indicador: indicador.codigo })}
            />
          )
        })}
      </div>

      {filtros ? (
        <div className="grid gap-4 lg:grid-cols-3">
          <div className="lg:col-span-2">
            <Evolucao municipio={dados} filtros={filtros} />
          </div>
          {/* sem contagem de estimados aqui: o gráfico marca cada ponto estimado */}
          <CartaoIndicador indicador={filtros.indicador} />
        </div>
      ) : (
        <SemDados />
      )}

      <Cartao
        titulo="Educação: resumo"
        subtitulo="Valor mais recente de cada indicador, rede pública. Clique no nome para ver a evolução."
      >
        <TabelaResumo
          indicadores={educacao}
          valores={dados.ultimos_valores}
          aoEscolher={(codigo) => alterar({ indicador: codigo })}
        />
      </Cartao>
    </Pagina>
  )
}

function Voltar() {
  return (
    <Link to="/" className="mb-1 inline-block text-sm text-faixa-texto-2 hover:text-faixa-texto">
      ← Painel
    </Link>
  )
}

function Evolucao({ municipio, filtros }: { municipio: MunicipioDetalhe; filtros: Filtros }) {
  const recorte = recorteDe(filtros)
  const serie = useSerie(recorte, municipio.codigo_ibge)
  const mesorregioes = useAgregados(recorte, 'mesorregiao')
  const estado = useAgregados(recorte, 'uf')

  const { indicador } = filtros
  const titulo = `Evolução: ${indicador.nome}`
  const subtitulo = [descreverRecorte(filtros.etapa, filtros.rede), 'pontos vazados são estimados']
    .filter(Boolean)
    .join(' · ')

  if (serie.isError) {
    return (
      <Cartao titulo={titulo}>
        <Falha erro={serie.error} />
      </Cartao>
    )
  }
  if (!serie.data) {
    return (
      <Cartao titulo={titulo}>
        <Carregando altura={340} />
      </Cartao>
    )
  }
  if (serie.data.pontos.length === 0) {
    return (
      <Cartao titulo={titulo}>
        <SemDados texto="O município não tem dados neste recorte." />
      </Cartao>
    )
  }

  const series: SerieTemporal[] = [{ nome: municipio.nome, pontos: serie.data.pontos }]
  // Comparar com média regional só faz sentido em indicadores de média; população (soma) teria outra escala.
  if (indicador.agregacao === 'MEDIA') {
    const daMesorregiao = (mesorregioes.data?.resultados ?? []).filter(
      (r) => r.codigo_ibge === municipio.mesorregiao.codigo_ibge,
    )
    series.push({ nome: 'Média da mesorregião', pontos: comoPontos(daMesorregiao) })
    series.push({ nome: 'Média PE', pontos: comoPontos(estado.data?.resultados ?? []) })
  }

  return (
    <Cartao
      titulo={titulo}
      subtitulo={subtitulo}
      atualizando={serie.isPlaceholderData || mesorregioes.isPlaceholderData}
    >
      <GraficoSerie series={series} indicador={indicador} />
      {indicador.agregacao === 'MEDIA' && (
        <p className="mt-2 text-xs text-texto-2">
          As médias são simples (cada município pesa 1) e não são o índice oficial da região.
        </p>
      )}
    </Cartao>
  )
}

function comoPontos(agregados: Agregado[]) {
  return agregados.map((a) => ({ ano: a.ano, valor: a.valor, estimado: a.estimados > 0 }))
}

const ETAPAS_RESUMO = [
  { etapa: 'AI', rotulo: 'Anos iniciais' },
  { etapa: 'AF', rotulo: 'Anos finais' },
  { etapa: 'EM', rotulo: 'Ensino médio' },
] as const

interface PropsResumo {
  indicadores: Indicador[]
  valores: ValorRecente[]
  aoEscolher: (codigo: string) => void
}

/** Indicadores de educação nas linhas e as etapas nas colunas, sempre na rede pública. */
function TabelaResumo({ indicadores, valores, aoEscolher }: PropsResumo) {
  function celula(indicador: Indicador, etapa: string) {
    const valor = valores.find(
      (v) => v.indicador === indicador.codigo && v.etapa === etapa && v.rede === 'PUBLICA',
    )
    if (!valor) return <span className="text-texto-2">—</span>
    return (
      <>
        {formatarValor(valor.valor, indicador)} <span className="text-xs text-texto-2">({valor.ano})</span>
        {valor.estimado && <SeloEstimado />}
      </>
    )
  }

  return (
    <div className="overflow-x-auto">
      <table className="numeros-tabulares w-full min-w-[560px] text-sm">
        <thead>
          <tr className="border-b border-borda text-left text-xs text-texto-2">
            <th className="py-1.5 pr-3 font-medium">Indicador</th>
            {ETAPAS_RESUMO.map((e) => (
              <th key={e.etapa} className="py-1.5 pr-3 text-right font-medium">
                {e.rotulo}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {indicadores.map((indicador) => (
            <tr key={indicador.codigo} className="border-b border-borda last:border-0">
              <td className="py-1.5 pr-3">
                <button
                  onClick={() => aoEscolher(indicador.codigo)}
                  className="text-left hover:text-destaque hover:underline"
                >
                  {indicador.nome}
                </button>
              </td>
              {ETAPAS_RESUMO.map((e) => (
                <td key={e.etapa} className="py-1.5 pr-3 text-right">
                  {celula(indicador, e.etapa)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

interface PropsDadoGeral {
  rotulo: string
  valor: string
  estimado?: boolean
  /** abre a evolução do indicador no gráfico acima */
  aoClicar?: () => void
}

/** Dado geral como KPI: rótulo e número grande, no mesmo formato dos destaques do painel. */
function DadoGeral({ rotulo, valor, estimado, aoClicar }: PropsDadoGeral) {
  const conteudo = (
    <>
      <span className="block text-sm text-texto-2">{rotulo}</span>
      <span className="numeros-tabulares inline-block text-2xl font-semibold text-numero">{valor}</span>
      {estimado && <SeloEstimado />}
    </>
  )
  const classe = 'rounded-xl border border-borda bg-superficie p-4 text-left shadow-cartao'
  if (!aoClicar) return <div className={classe}>{conteudo}</div>
  return (
    <button onClick={aoClicar} className={`${classe} hover:border-destaque`}>
      {conteudo}
    </button>
  )
}
