import { createBrowserRouter, Link, RouterProvider } from 'react-router'

import { Caixa } from './componentes/Cartao'
import { Layout } from './componentes/Layout'
import { Pagina } from './componentes/Pagina'
import { Metodologia } from './paginas/Metodologia'
import { Municipio } from './paginas/Municipio'
import { Painel } from './paginas/Painel'

const rotas = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { path: '/', element: <Painel /> },
      { path: '/municipios/:codigo', element: <Municipio /> },
      { path: '/metodologia', element: <Metodologia /> },
      { path: '*', element: <PaginaInexistente /> },
    ],
  },
])

export function App() {
  return <RouterProvider router={rotas} />
}

function PaginaInexistente() {
  return (
    <Pagina titulo="Página não encontrada">
      <Caixa>
        <Link to="/" className="text-sm text-destaque hover:underline">
          Voltar ao painel
        </Link>
      </Caixa>
    </Pagina>
  )
}
