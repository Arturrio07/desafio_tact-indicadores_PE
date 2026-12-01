// Estados de uma consulta: carregando a primeira vez, falha e ausência de dados.

import { mensagemDeErro } from '../api/cliente'

export function Carregando({ altura = 200 }: { altura?: number }) {
  return (
    <div
      style={{ height: altura }}
      className="flex items-center justify-center text-sm text-texto-2"
      aria-busy
    >
      Carregando…
    </div>
  )
}

export function Falha({ erro }: { erro: unknown }) {
  return (
    <div role="alert" className="rounded-lg bg-aviso-fundo p-3 text-sm text-aviso">
      {mensagemDeErro(erro)}
    </div>
  )
}

export function SemDados({ texto = 'Sem dados para esta combinação de filtros.' }: { texto?: string }) {
  return <p className="py-8 text-center text-sm text-texto-2">{texto}</p>
}

/** Nenhum indicador tem dados ainda: o ETL está rodando (a lista de indicadores é consultada de novo sozinha). */
export function CargaEmAndamento() {
  return (
    <div className="mx-auto max-w-xl py-16 text-center" aria-busy>
      <p className="text-lg font-semibold">Carga dos dados em andamento</p>
      <p className="mt-2 text-sm text-texto-2">
        Na primeira vez, o ETL baixa os arquivos do INEP e do IBGE e leva alguns minutos. Esta página se
        atualiza sozinha quando os primeiros indicadores chegarem.
      </p>
    </div>
  )
}
