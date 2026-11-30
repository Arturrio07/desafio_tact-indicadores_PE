import { createBrowserRouter, Link, RouterProvider } from 'react-router'

import { Layout } from './componentes/Layout'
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
    <div className="py-16 text-center">
      <p className="text-lg font-semibold">Página não encontrada</p>
      <Link to="/" className="mt-2 inline-block text-sm text-destaque hover:underline">
        Voltar ao painel
      </Link>
    </div>
  )
}
