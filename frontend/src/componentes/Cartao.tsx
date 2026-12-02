import type { ReactNode } from 'react'

// Fundo branco com sombra suave (no escuro, azul-marinho com borda): a base de todo bloco do dashboard.
const CLASSE_CAIXA = 'rounded-xl border border-borda bg-superficie shadow-cartao'

/** Bloco sem título, para estados (carregando, falha) e conteúdo solto. */
export function Caixa({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`${CLASSE_CAIXA} p-4 ${className}`}>{children}</div>
}

interface Props {
  titulo: string
  subtitulo?: ReactNode
  /** controles no canto do cartão (ex.: alternar melhores/piores) */
  acoes?: ReactNode
  /** esmaece o conteúdo enquanto os dados novos chegam, sem trocar por "carregando" */
  atualizando?: boolean
  className?: string
  children: ReactNode
}

export function Cartao({ titulo, subtitulo, acoes, atualizando, className = '', children }: Props) {
  return (
    <section className={`${CLASSE_CAIXA} p-4 ${className}`}>
      <header className="mb-2 flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold">{titulo}</h2>
          {subtitulo && <p className="mt-0.5 text-xs text-texto-2">{subtitulo}</p>}
        </div>
        {acoes}
      </header>
      <div className={`transition-opacity ${atualizando ? 'opacity-50' : ''}`}>{children}</div>
    </section>
  )
}

/** Marca "estimado" ao lado de um valor interpolado ou derivado de estimativa. */
export function SeloEstimado() {
  return (
    <span
      title="Valor interpolado ou calculado a partir de uma estimativa. Veja a metodologia."
      className="ml-1.5 rounded bg-aviso-fundo px-1.5 py-0.5 text-[11px] font-medium text-aviso"
    >
      estimado
    </span>
  )
}
