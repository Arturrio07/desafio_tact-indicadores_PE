// Moldura de todas as páginas: cabeçalho com navegação e busca, conteúdo e rodapé com as fontes.

import { NavLink, Outlet } from 'react-router'

import { BuscaMunicipio } from './BuscaMunicipio'

export function Layout() {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-borda bg-superficie">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 gap-y-3 px-4 py-3 sm:px-6">
          <NavLink to="/" className="flex items-center gap-2">
            <Logo />
            <span className="font-semibold">Indicadores PE</span>
          </NavLink>
          <nav className="flex gap-1 text-sm">
            <ItemMenu para="/">Painel</ItemMenu>
            <ItemMenu para="/metodologia">Metodologia</ItemMenu>
          </nav>
          <div className="w-full sm:ml-auto sm:w-auto">
            <BuscaMunicipio />
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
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
      className={({ isActive }) =>
        `rounded-md px-3 py-1.5 ${isActive ? 'bg-destaque-suave font-medium text-destaque' : 'text-texto-2 hover:text-texto'}`
      }
    >
      {children}
    </NavLink>
  )
}

function Logo() {
  return (
    <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden className="text-destaque">
      <rect x="3" y="12" width="4" height="9" rx="1" fill="currentColor" opacity="0.45" />
      <rect x="10" y="7" width="4" height="14" rx="1" fill="currentColor" opacity="0.7" />
      <rect x="17" y="3" width="4" height="18" rx="1" fill="currentColor" />
    </svg>
  )
}
