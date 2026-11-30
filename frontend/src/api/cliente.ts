import axios from 'axios'

import type { ErroApi } from './tipos'

// Em desenvolvimento, /api passa pelo proxy do Vite até o Django (vite.config.ts).
// Em outro ambiente, VITE_API_URL aponta para a API (ex.: https://servidor/api).
export const cliente = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? '/api',
  timeout: 15_000,
})

/** Texto para mostrar ao usuário a partir de um erro de requisição, usando o formato único da API. */
export function mensagemDeErro(erro: unknown): string {
  if (axios.isAxiosError<ErroApi>(erro)) {
    const corpo = erro.response?.data?.erro
    if (corpo) {
      const detalhes = Object.values(corpo.detalhes ?? {}).flat()
      return detalhes.length ? `${corpo.mensagem} ${detalhes.join(' ')}` : corpo.mensagem
    }
    if (!erro.response) return 'Não foi possível falar com a API. Ela está rodando?'
  }
  return 'Erro inesperado ao carregar os dados.'
}
