// O que o indicador mede e como o número é obtido (campo `calculo` do catálogo), sempre ao lado dos dados.

import type { Indicador } from '../api/tipos'

interface Props {
  indicador: Indicador
  /** quantos valores do recorte atual são estimados (interpolados ou derivados de estimativa) */
  estimados?: number
}

export function CartaoIndicador({ indicador, estimados = 0 }: Props) {
  return (
    <section className="h-full rounded-xl border border-borda bg-superficie p-4 shadow-cartao">
      <h2 className="text-base font-semibold">{indicador.nome}</h2>
      <p className="mt-1 text-xs text-texto-2">{indicador.descricao}</p>

      <div className="mt-2 rounded-lg bg-destaque-suave p-2.5 text-[13px]">
        <p className="font-medium text-destaque">Como é calculado</p>
        <p className="mt-1">{indicador.calculo}</p>
      </div>

      {estimados > 0 && (
        <p className="mt-2 rounded-lg bg-aviso-fundo p-2.5 text-xs text-aviso">
          {estimados === 1 ? '1 valor' : `${estimados} valores`} deste recorte{' '}
          {estimados === 1 ? 'é estimado' : 'são estimados'} (marcados com “estimado”), conforme o cálculo
          acima.
        </p>
      )}

      <p className="mt-2 text-xs text-texto-2">
        Fonte:{' '}
        <a
          href={indicador.fonte.url}
          target="_blank"
          rel="noreferrer"
          className="underline hover:text-destaque"
        >
          {indicador.fonte.nome}
        </a>
      </p>
    </section>
  )
}
