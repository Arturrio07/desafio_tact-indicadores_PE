// Ranking em tabela: os 10 do topo ou do fim, ou a lista inteira. É também a versão em texto do mapa.

import { useState } from 'react'
import { Link } from 'react-router'

import type { Indicador, ItemRanking } from '../api/tipos'
import { formatarValor } from '../utils/formato'
import { SeloEstimado } from './Cartao'

const QUANTIDADE_INICIAL = 10

interface Props {
  /** ranking completo, melhores primeiro (ou maiores, nos indicadores neutros) */
  itens: ItemRanking[]
  indicador: Indicador
  /** na coluna estreita do painel (telas grandes), sem a coluna de mesorregião */
  compacta?: boolean
}

export function TabelaRanking({ itens, indicador, compacta = false }: Props) {
  const [lado, setLado] = useState<'topo' | 'fim'>('topo')
  const [completo, setCompleto] = useState(false)

  const neutro = indicador.maior_melhor === null
  const ordenados = lado === 'topo' ? itens : [...itens].reverse()
  const visiveis = completo ? ordenados : ordenados.slice(0, QUANTIDADE_INICIAL)
  // a mesorregião aparece em telas a partir de "sm"; no modo compacto, some de novo em "lg" (coluna estreita)
  const colunaMesorregiao = compacta ? 'hidden sm:table-cell lg:hidden' : 'hidden sm:table-cell'

  return (
    <div>
      <div className="mb-2 inline-flex rounded-lg border border-borda p-0.5 text-sm" role="group">
        <Alternador ativo={lado === 'topo'} aoClicar={() => setLado('topo')}>
          {neutro ? 'Maiores' : 'Melhores'}
        </Alternador>
        <Alternador ativo={lado === 'fim'} aoClicar={() => setLado('fim')}>
          {neutro ? 'Menores' : 'Piores'}
        </Alternador>
      </div>

      <table className="numeros-tabulares w-full text-sm">
        <thead>
          <tr className="border-b border-borda text-left text-xs text-texto-2">
            <th className="py-1.5 pr-2 font-medium">#</th>
            <th className="py-1.5 pr-2 font-medium">Município</th>
            <th className={`py-1.5 pr-2 font-medium ${colunaMesorregiao}`}>Mesorregião</th>
            <th className="py-1.5 text-right font-medium">
              {indicador.unidade === 'índice' ? 'Valor' : indicador.unidade}
            </th>
          </tr>
        </thead>
        <tbody>
          {visiveis.map((item) => (
            <tr key={item.municipio.codigo_ibge} className="border-b border-borda last:border-0">
              <td className="py-1.5 pr-2 text-texto-2">{item.posicao}º</td>
              <td className="py-1.5 pr-2">
                <Link
                  to={`/municipios/${item.municipio.codigo_ibge}`}
                  className="hover:text-destaque hover:underline"
                >
                  {item.municipio.nome}
                </Link>
              </td>
              <td className={`py-1.5 pr-2 text-texto-2 ${colunaMesorregiao}`}>{item.mesorregiao}</td>
              <td className="py-1.5 text-right">
                {formatarValor(item.valor, indicador)}
                {item.estimado && <SeloEstimado />}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {itens.length > QUANTIDADE_INICIAL && (
        <button onClick={() => setCompleto(!completo)} className="mt-2 text-sm text-destaque hover:underline">
          {completo ? 'Mostrar menos' : `Ver os ${itens.length} municípios`}
        </button>
      )}
    </div>
  )
}

function Alternador({
  ativo,
  aoClicar,
  children,
}: {
  ativo: boolean
  aoClicar: () => void
  children: string
}) {
  return (
    <button
      onClick={aoClicar}
      aria-pressed={ativo}
      className={`rounded-md px-3 py-1 ${ativo ? 'bg-destaque-suave font-medium text-destaque' : 'text-texto-2'}`}
    >
      {children}
    </button>
  )
}
