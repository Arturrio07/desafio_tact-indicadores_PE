// Moldura de todas as páginas: cabeçalho escuro com a marca, as abas e a busca, o conteúdo (cada página monta
// a sua faixa com `Pagina`, que continua este cabeçalho) e o rodapé com as fontes.

import { NavLink, Outlet } from 'react-router'

import { BuscaMunicipio } from './BuscaMunicipio'

export function Layout() {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="bg-faixa text-faixa-texto">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-8 gap-y-2 px-4 py-2 sm:px-6">
          <NavLink to="/" className="flex items-center gap-2.5">
            <Logo />
            <span className="leading-tight">
              <span className="block font-semibold">Indicadores PE</span>
              <span className="block text-xs text-faixa-texto-2">Educação e economia dos municípios</span>
            </span>
          </NavLink>
          <nav className="flex gap-4 self-stretch text-sm">
            <ItemMenu para="/">Painel</ItemMenu>
            <ItemMenu para="/metodologia">Metodologia</ItemMenu>
          </nav>
          <div className="w-full sm:ml-auto sm:w-auto">
            <BuscaMunicipio />
          </div>
        </div>
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-borda py-4 text-center text-xs text-texto-2">
        Dados abertos do INEP (IDEB e indicadores do Censo Escolar) e do IBGE (população, PIB e malha
        municipal).
      </footer>
    </div>
  )
}

function ItemMenu({ para, children }: { para: string; children: string }) {
  return (
    <NavLink
      to={para}
      end
      // aba sublinhada, como nos painéis de BI
      className={({ isActive }) =>
        `flex items-center border-b-2 px-1 ${isActive ? 'border-faixa-texto font-medium text-faixa-texto' : 'border-transparent text-faixa-texto-2 hover:text-faixa-texto'}`
      }
    >
      {children}
    </NavLink>
  )
}

function Logo() {
  return (
    <svg
      width="30"
      height="30"
      viewBox="0 0 24 24"
      aria-hidden
      className="rounded-lg bg-white/10 p-1 text-[#a5b1ff]"
    >
      <rect x="3" y="12" width="4" height="9" rx="1" fill="currentColor" opacity="0.45" />
      <rect x="10" y="7" width="4" height="14" rx="1" fill="currentColor" opacity="0.7" />
      <rect x="17" y="3" width="4" height="18" rx="1" fill="currentColor" />
    </svg>
  )
}
