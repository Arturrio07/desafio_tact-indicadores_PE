// Mini gráfico de linha (sparkline) para o cartão de destaque: só a forma da série, com o ano escolhido marcado.
// Uma série só e sem eixos: os números exatos estão no próprio cartão e na página do município.

interface Ponto {
  ano: number
  valor: number
}

interface Props {
  pontos: Ponto[]
  anoDestacado: number
  /** texto para leitores de tela, já que o gráfico não tem rótulos */
  descricao: string
}

const LARGURA = 220
const ALTURA = 56
const MARGEM = 5

export function Tendencia({ pontos, anoDestacado, descricao }: Props) {
  if (pontos.length < 2) return null
  const ordenados = [...pontos].sort((a, b) => a.ano - b.ano)
  const anos = ordenados.map((p) => p.ano)
  const valores = ordenados.map((p) => p.valor)
  const [anoMin, anoMax] = [anos[0], anos[anos.length - 1]]
  const [min, max] = [Math.min(...valores), Math.max(...valores)]

  const x = (ano: number) => MARGEM + ((ano - anoMin) / (anoMax - anoMin)) * (LARGURA - 2 * MARGEM)
  // série constante: linha no meio, em vez de dividir por zero
  const y = (valor: number) =>
    max === min ? ALTURA / 2 : ALTURA - MARGEM - ((valor - min) / (max - min)) * (ALTURA - 2 * MARGEM)
  const destacado = ordenados.find((p) => p.ano === anoDestacado)

  return (
    <figure className="text-texto-2">
      <svg
        width={LARGURA}
        height={ALTURA}
        viewBox={`0 0 ${LARGURA} ${ALTURA}`}
        role="img"
        aria-label={descricao}
      >
        <polyline
          points={ordenados.map((p) => `${x(p.ano)},${y(p.valor)}`).join(' ')}
          fill="none"
          stroke="var(--destaque)"
          strokeWidth={2}
          strokeLinejoin="round"
          strokeLinecap="round"
        />
        {destacado && (
          <circle
            cx={x(destacado.ano)}
            cy={y(destacado.valor)}
            r={4.5}
            fill="var(--destaque)"
            stroke="var(--superficie)"
            strokeWidth={2}
          />
        )}
      </svg>
      <figcaption className="numeros-tabulares flex justify-between text-[11px]">
        <span>{anoMin}</span>
        <span>{anoMax}</span>
      </figcaption>
    </figure>
  )
}
