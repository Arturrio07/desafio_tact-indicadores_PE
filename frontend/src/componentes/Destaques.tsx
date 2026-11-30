// Números de destaque do recorte: o valor de Pernambuco (agregado), os extremos e a cobertura.

import type { ReactNode } from 'react'
import { Link } from 'react-router'

import type { Agregado, Indicador, ItemRanking } from '../api/tipos'
import { formatarValor } from '../utils/formato'
import { SeloEstimado } from './Cartao'

interface Props {
  indicador: Indicador
  /** ranking completo, melhores primeiro */
  ranking: ItemRanking[]
  estado: Agregado | undefined
  totalMunicipios: number
}

export function Destaques({ indicador, ranking, estado, totalMunicipios }: Props) {
  const primeiro = ranking[0]
  const ultimo = ranking[ranking.length - 1]
  const neutro = indicador.maior_melhor === null
  const soma = indicador.agregacao === 'SOMA'

  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <Bloco
        rotulo={soma ? 'Total de Pernambuco' : 'Média dos municípios'}
        valor={estado ? formatarValor(estado.valor, indicador) : '—'}
        nota={soma ? 'soma dos municípios' : 'média simples, não é o índice oficial de PE'}
      />
      {primeiro && (
        <Bloco
          rotulo={neutro ? 'Maior valor' : 'Melhor município'}
          valor={formatarValor(primeiro.valor, indicador)}
          nota={<NomeMunicipio item={primeiro} empatados={contarEmpates(ranking, primeiro)} />}
        />
      )}
      {ultimo && (
        <Bloco
          rotulo={neutro ? 'Menor valor' : 'Pior município'}
          valor={formatarValor(ultimo.valor, indicador)}
          nota={<NomeMunicipio item={ultimo} empatados={contarEmpates(ranking, ultimo)} />}
        />
      )}
      <Bloco
        rotulo="Municípios com dado"
        valor={`${ranking.length} de ${totalMunicipios}`}
        nota={
          ranking.length < totalMunicipios ? 'os demais não têm este recorte na fonte' : 'cobertura completa'
        }
      />
    </div>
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

function Bloco({ rotulo, valor, nota }: { rotulo: string; valor: string; nota: ReactNode }) {
  return (
    <div className="rounded-xl border border-borda bg-superficie p-4">
      <p className="text-xs font-medium text-texto-2">{rotulo}</p>
      <p className="mt-1 text-2xl font-semibold">{valor}</p>
      <p className="mt-1 text-xs text-texto-2">{nota}</p>
    </div>
  )
}
