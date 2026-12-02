// Cores dos gráficos (o ECharts precisa do hex; o resto da interface usa as variáveis de src/index.css).
// Paletas validadas para daltonismo (validate_palette.js do skill de dataviz), nos dois modos: uma cor por série,
// em ordem fixa, com o índigo da identidade visual primeiro; a escala do mapa usa um só tom (índigo), gerada em
// OKLCH com passos iguais de luminosidade, e o tom mais fraco ainda se separa da superfície.

import { useSyncExternalStore } from 'react'

export interface Cores {
  superficie: string
  texto: string
  texto2: string
  grade: string
  eixo: string
  semDado: string
  /** séries categóricas, sempre nesta ordem: município, mesorregião, Pernambuco */
  series: [string, string, string]
  /** escala sequencial do mapa, do menor para o maior valor */
  escala: string[]
  /** pontos sem destaque (forma "ênfase": um grupo em cor, o resto em cinza) */
  contexto: string
}

// do claro ao escuro; cada modo tem a sua, porque a ponta perto da superfície muda
const INDIGO_CLARO = ['#9aa6fe', '#7e88fe', '#686eee', '#5456d4', '#423ebb', '#3123a2', '#230286']
const INDIGO_ESCURO = ['#dee3ff', '#c1caff', '#a5b1ff', '#8b96ff', '#737afc', '#6064e4', '#4e4ecc']

const CLARO: Cores = {
  superficie: '#ffffff',
  texto: '#1b1b2f',
  texto2: '#5c6078',
  grade: '#e8e9f2',
  eixo: '#c3c5d6',
  semDado: '#e8e9f2',
  series: ['#4f46e5', '#f47230', '#00b894'],
  escala: INDIGO_CLARO,
  contexto: '#c3c5d6',
}

// No escuro, "mais" é mais claro: a escala inverte, para que o menor valor se aproxime da superfície.
const ESCURO: Cores = {
  superficie: '#161d33',
  texto: '#eef0f8',
  texto2: '#a3a9c2',
  grade: '#262f4d',
  eixo: '#3a4466',
  semDado: '#262f4d',
  series: ['#818cf8', '#e76624', '#00a888'],
  escala: [...INDIGO_ESCURO].reverse(),
  contexto: '#4a5375',
}

const consultaEscuro = () => window.matchMedia('(prefers-color-scheme: dark)')

function assinar(aoMudar: () => void) {
  const consulta = consultaEscuro()
  consulta.addEventListener('change', aoMudar)
  return () => consulta.removeEventListener('change', aoMudar)
}

/** As cores do modo atual (claro ou escuro), atualizadas quando o sistema troca de modo. */
export function useCores(): Cores {
  const escuro = useSyncExternalStore(assinar, () => consultaEscuro().matches)
  return escuro ? ESCURO : CLARO
}
