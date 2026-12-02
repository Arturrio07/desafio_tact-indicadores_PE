// Busca de município no cabeçalho: filtra a lista dos 185 no próprio navegador (sem acento e sem maiúscula)
// e abre a página do escolhido. Navegável pelo teclado (setas, Enter, Esc).

import { type KeyboardEvent, useState } from 'react'
import { useNavigate } from 'react-router'

import { useMunicipios } from '../api/consultas'
import { normalizarBusca } from '../utils/formato'

const MAXIMO_SUGESTOES = 8

export function BuscaMunicipio() {
  const { data: municipios = [] } = useMunicipios()
  const navegar = useNavigate()
  const [texto, setTexto] = useState('')
  const [destacado, setDestacado] = useState(0)

  const termo = normalizarBusca(texto)
  const sugestoes = termo
    ? municipios.filter((m) => normalizarBusca(m.nome).includes(termo)).slice(0, MAXIMO_SUGESTOES)
    : []

  function abrir(codigo: number) {
    setTexto('')
    navegar(`/municipios/${codigo}`)
  }

  function aoTeclar(evento: KeyboardEvent<HTMLInputElement>) {
    if (evento.key === 'ArrowDown') setDestacado((i) => Math.min(i + 1, sugestoes.length - 1))
    else if (evento.key === 'ArrowUp') setDestacado((i) => Math.max(i - 1, 0))
    else if (evento.key === 'Enter' && sugestoes[destacado]) abrir(sugestoes[destacado].codigo_ibge)
    else if (evento.key === 'Escape') setTexto('')
  }

  return (
    <div className="relative w-full sm:w-64">
      <input
        type="search"
        value={texto}
        onChange={(e) => {
          setTexto(e.target.value)
          setDestacado(0)
        }}
        onKeyDown={aoTeclar}
        placeholder="Buscar município…"
        aria-label="Buscar município"
        role="combobox"
        aria-expanded={sugestoes.length > 0}
        aria-controls="sugestoes-municipio"
        className="w-full rounded-lg border border-white/15 bg-white/10 px-3 py-2 text-sm text-faixa-texto placeholder:text-faixa-texto-2 focus:outline-2 focus:outline-faixa-texto-2"
      />
      {sugestoes.length > 0 && (
        <ul
          id="sugestoes-municipio"
          role="listbox"
          className="absolute z-10 mt-1 w-full overflow-hidden rounded-lg border border-borda bg-superficie shadow-lg"
        >
          {sugestoes.map((m, i) => (
            <li
              key={m.codigo_ibge}
              role="option"
              aria-selected={i === destacado}
              onMouseDown={() => abrir(m.codigo_ibge)}
              onMouseEnter={() => setDestacado(i)}
              className={`cursor-pointer px-3 py-2 text-sm ${i === destacado ? 'bg-destaque-suave' : ''}`}
            >
              {m.nome} <span className="text-xs text-texto-2">· {m.mesorregiao.nome}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
