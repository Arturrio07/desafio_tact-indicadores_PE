// Moldura de cada página, no estilo dos painéis de BI: uma faixa escura com o título e os controles (filtros),
// continuando o cabeçalho, e o conteúdo em cartões que "sobem" sobre a faixa.

import type { ReactNode } from 'react'

interface Props {
  titulo: ReactNode
  subtitulo?: ReactNode
  /** acima do título (ex.: link de voltar) */
  antes?: ReactNode
  /** filtros e afins, dentro da faixa */
  controles?: ReactNode
  children: ReactNode
}

export function Pagina({ titulo, subtitulo, antes, controles, children }: Props) {
  return (
    <>
      <div className="bg-linear-to-b from-faixa to-faixa-fim text-faixa-texto">
        {/* em telas grandes, título à esquerda e filtros à direita, numa linha só: menos altura */}
        <div className="mx-auto flex max-w-7xl flex-wrap items-end justify-between gap-x-6 gap-y-3 px-4 pt-2 pb-14 sm:px-6">
          <div className="min-w-0">
            {antes}
            <h1 className="text-xl font-semibold">{titulo}</h1>
            {subtitulo && <p className="mt-0.5 max-w-xl text-sm text-faixa-texto-2">{subtitulo}</p>}
          </div>
          {controles}
        </div>
      </div>
      {/* -mt: o primeiro bloco do conteúdo fica metade sobre a faixa */}
      <div className="relative mx-auto -mt-10 max-w-7xl space-y-4 px-4 pb-6 sm:px-6">{children}</div>
    </>
  )
}
