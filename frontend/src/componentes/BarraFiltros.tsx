// Uma linha de filtros acima de tudo o que eles controlam, na faixa escura do topo (ver Pagina). Etapa e rede
// só aparecem quando há escolha.

import type { ReactNode } from 'react'

import type { Indicador } from '../api/tipos'
import { type Filtros, type Pedido, temDados } from '../filtros'
import { NOMES_ETAPA, NOMES_REDE } from '../utils/formato'

const CLASSE_SELECT =
  'rounded-lg border border-borda bg-superficie px-3 py-2 text-sm text-texto focus:outline-2 focus:outline-faixa-texto-2'

const CATEGORIAS: Record<Indicador['categoria'], string> = {
  educacao: 'Educação (INEP)',
  demografia: 'Demografia (IBGE)',
  economia: 'Economia (IBGE)',
}

interface Props {
  indicadores: Indicador[]
  filtros: Filtros
  alterar: (mudanca: Pedido) => void
  /** a página do município não filtra por ano: mostra a série inteira */
  comAno?: boolean
}

export function BarraFiltros({ indicadores, filtros, alterar, comAno = true }: Props) {
  const { opcoes } = filtros
  const semDados = indicadores.filter((i) => !temDados(i)).length
  const porCategoria = Object.entries(CATEGORIAS).map(([categoria, rotulo]) => ({
    rotulo,
    itens: indicadores.filter((i) => i.categoria === categoria),
  }))

  return (
    <div className="flex flex-wrap items-end gap-3">
      <Campo rotulo="Indicador">
        <select
          value={filtros.indicador.codigo}
          onChange={(e) => alterar({ indicador: e.target.value })}
          className={CLASSE_SELECT}
        >
          {porCategoria.map((grupo) => (
            <optgroup key={grupo.rotulo} label={grupo.rotulo}>
              {grupo.itens.map((i) => (
                <option key={i.codigo} value={i.codigo} disabled={!temDados(i)}>
                  {temDados(i) ? i.nome : `${i.nome} (sem dados ainda)`}
                </option>
              ))}
            </optgroup>
          ))}
        </select>
      </Campo>

      {opcoes.etapas.length > 1 && (
        <Campo rotulo="Etapa">
          <select
            value={filtros.etapa}
            onChange={(e) => alterar({ etapa: e.target.value })}
            className={CLASSE_SELECT}
          >
            {opcoes.etapas.map((etapa) => (
              <option key={etapa} value={etapa}>
                {NOMES_ETAPA[etapa]}
              </option>
            ))}
          </select>
        </Campo>
      )}

      {opcoes.redes.length > 1 && (
        <Campo rotulo="Rede">
          <select
            value={filtros.rede}
            onChange={(e) => alterar({ rede: e.target.value })}
            className={CLASSE_SELECT}
          >
            {opcoes.redes.map((rede) => (
              <option key={rede} value={rede}>
                {NOMES_REDE[rede]}
              </option>
            ))}
          </select>
        </Campo>
      )}

      {comAno && (
        <Campo rotulo="Ano">
          <select
            value={filtros.ano}
            onChange={(e) => alterar({ ano: e.target.value })}
            className={CLASSE_SELECT}
          >
            {[...opcoes.anos].reverse().map((ano) => (
              <option key={ano} value={ano}>
                {ano}
              </option>
            ))}
          </select>
        </Campo>
      )}

      {semDados > 0 && (
        <p className="pb-2 text-xs text-faixa-texto-2" role="status">
          Carga em andamento: {semDados}{' '}
          {semDados === 1 ? 'indicador ainda sem dados' : 'indicadores ainda sem dados'}. A página se atualiza
          sozinha.
        </p>
      )}
    </div>
  )
}

function Campo({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-xs font-medium text-faixa-texto-2">
      {rotulo}
      {children}
    </label>
  )
}
