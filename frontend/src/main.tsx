import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import { App } from './App'
import './index.css'

// Os dados só mudam quando o ETL roda: sem recarregar ao voltar para a aba, e uma nova tentativa em caso de falha.
const consultas = new QueryClient({
  defaultOptions: { queries: { refetchOnWindowFocus: false, retry: 1 } },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={consultas}>
      <App />
    </QueryClientProvider>
  </StrictMode>,
)
