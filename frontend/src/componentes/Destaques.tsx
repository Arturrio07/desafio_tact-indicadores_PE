// Números de destaque do recorte. O principal é o valor de Pernambuco (média simples dos municípios, ou a soma
// na população), com a variação desde o ano anterior e a tendência da série; ao lado, o melhor e o pior município.

import type { ReactNode } from 'react'
import { Link } from 'react-router'

import type { Agregado, Indicador, ItemRanking } from '../api/tipos'
import { type Comparacao, compararComAnterior } from '../utils/estatistica'
import { formatarDiferenca, formatarValor } from '../utils/formato'
import { Caixa, SeloEstimado } from './Cartao'
import { Tendencia } from './graficos/Tendencia'

interface Props {
  indicador: Indicador
  ano: number
  /** ranking completo, melhores primeiro */
  ranking: ItemRanking[]
  /** série de Pernambuco (agregado por UF, todos os anos) */
  serieEstado: Agregado[]
  totalMunicipios: number
}

export function Destaques({ indicador, ano, ranking, serieEstado, totalMunicipios }: Props) {
  const primeiro = ranking[0]
  const ultimo = ranking[ranking.length - 1]
  const neutro = indicador.maior_melhor === null

  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      <ValorDoEstado
        indicador={indicador}
        ano={ano}
        serie={serieEstado}
        comDado={ranking.length}
        totalMunicipios={totalMunicipios}
      />
      {primeiro && (
        <Bloco
          rotulo={neutro ? 'Maior valor' : 'Melhor município'}
          valor={formatarValor(primeiro.valor, indicador)}
        >
          <NomeMunicipio item={primeiro} empatados={contarEmpates(ranking, primeiro)} />
        </Bloco>
      )}
      {ultimo && (
        <Bloco
          rotulo={neutro ? 'Menor valor' : 'Pior município'}
          valor={formatarValor(ultimo.valor, indicador)}
        >
          <NomeMunicipio item={ultimo} empatados={contarEmpates(ranking, ultimo)} />
        </Bloco>
      )}
    </div>
  )
}

interface PropsEstado {
  indicador: Indicador
  ano: number
  serie: Agregado[]
  comDado: number
  totalMunicipios: number
}

/** Cartão principal, com o dobro da largura: o número que resume o estado e para onde ele está indo. */
function ValorDoEstado({ indicador, ano, serie, comDado, totalMunicipios }: PropsEstado) {
  const soma = indicador.agregacao === 'SOMA'
  const atual = serie.find((p) => p.ano === ano)
  const comparacao = compararComAnterior(serie, ano, indicador.maior_melhor)

  return (
    <Caixa className="col-span-2 flex items-center justify-between gap-4">
      <div className="min-w-0">
        <p className="text-sm text-texto-2">
          {soma ? 'Total de Pernambuco' : 'Média dos municípios de PE'} · {ano}
        </p>
        <p className="numeros-tabulares mt-1 text-5xl font-bold tracking-tight text-numero">
          {atual ? formatarValor(atual.valor, indicador) : '—'}
          {atual && atual.estimados > 0 && <SeloEstimado />}
        </p>
        {comparacao && <Variacao comparacao={comparacao} indicador={indicador} />}
        <p className="mt-2 text-xs text-texto-2">
          {soma ? 'Soma dos municípios' : 'Média simples, não é o índice oficial'} · {comDado} de{' '}
          {totalMunicipios} com dado
        </p>
      </div>
      <div className="hidden shrink-0 sm:block">
        <Tendencia
          pontos={serie}
          anoDestacado={ano}
          descricao={`Evolução de ${indicador.nome} em Pernambuco: ${serie
            .map((p) => `${p.ano} ${formatarValor(p.valor, indicador)}`)
            .join('; ')}`}
        />
      </div>
    </Caixa>
  )
}

const ESTILO_SENTIDO: Record<Comparacao['sentido'], { classe: string; palavra: string }> = {
  melhora: { classe: 'bg-bom-fundo text-bom', palavra: 'melhora' },
  piora: { classe: 'bg-ruim-fundo text-ruim', palavra: 'piora' },
  estavel: { classe: 'bg-destaque-suave text-texto-2', palavra: 'estável' },
  // população e PIB não têm lado bom: só a direção, sem cor de julgamento
  neutro: { classe: 'bg-destaque-suave text-texto-2', palavra: '' },
}

/** "▲ +0,6 desde 2023 · melhora": seta e palavra, além da cor, para não depender só dela. */
function Variacao({ comparacao, indicador }: { comparacao: Comparacao; indicador: Indicador }) {
  const { sentido, diferenca, anoAnterior, valorAnterior } = comparacao
  const estilo = ESTILO_SENTIDO[sentido]
  const seta = diferenca > 0 ? '▲' : diferenca < 0 ? '▼' : '■'
  return (
    <p
      className={`mt-2 inline-flex rounded-full px-2.5 py-0.5 text-sm font-medium ${estilo.classe}`}
      title={`${anoAnterior}: ${formatarValor(valorAnterior, indicador)}`}
    >
      {seta} {formatarDiferenca(diferenca, indicador)} desde {anoAnterior}
      {estilo.palavra && ` · ${estilo.palavra}`}
    </p>
  )
}

/** Quantos outros municípios têm exatamente o mesmo valor (ex.: vários com abandono 0%). */
function contarEmpates(ranking: ItemRanking[], item: ItemRanking): number {
  return ranking.filter((outro) => outro.valor === item.valor).length - 1
}

function NomeMunicipio({ item, empatados }: { item: ItemRanking; empatados: number }) {
  return (
    <>
      <Link to={`/municipios/${item.municipio.codigo_ibge}`} className="underline hover:text-destaque">
        {item.municipio.nome}
      </Link>
      {item.estimado && <SeloEstimado />}
      {empatados > 0 && ` e mais ${empatados} com o mesmo valor`}
    </>
  )
}

/** KPI secundário: rótulo, número, divisória e o município embaixo. */
function Bloco({ rotulo, valor, children }: { rotulo: string; valor: string; children: ReactNode }) {
  return (
    <Caixa>
      <p className="text-sm text-texto-2">{rotulo}</p>
      <p className="numeros-tabulares text-2xl font-semibold text-numero">{valor}</p>
      <p className="mt-2 border-t border-borda pt-1.5 text-xs text-texto-2">{children}</p>
    </Caixa>
  )
}
