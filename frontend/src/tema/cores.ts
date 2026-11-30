// Cores dos gráficos (o ECharts precisa do hex; o resto da interface usa as variáveis de src/index.css).
// Paleta de referência validada para daltonismo: uma cor por série, em ordem fixa; a escala do mapa usa um
// só tom (azul), do claro ao escuro.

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

const AZUL = ['#cce3fd', '#9dc8f7', '#6aabf1', '#338ced', '#2370cd', '#1757ac', '#0e3d7e']

const CLARO: Cores = {
  superficie: '#ffffff',
  texto: '#191919',
  texto2: '#5f6368',
  grade: '#e7e7e7',
  eixo: '#c2c2c2',
  semDado: '#e7e7e7',
  series: ['#257de0', '#f47230', '#00b894'],
  escala: AZUL,
  contexto: '#c2c2c2',
}

// No escuro, "mais" é mais claro: a escala inverte, para que o menor valor se aproxime da superfície.
const ESCURO: Cores = {
  superficie: '#191919',
  texto: '#efefef',
  texto2: '#a3a3a3',
  grade: '#303030',
  eixo: '#474747',
  semDado: '#303030',
  series: ['#338ced', '#e76624', '#00a888'],
  escala: [...AZUL].reverse(),
  contexto: '#5a5a5a',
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
