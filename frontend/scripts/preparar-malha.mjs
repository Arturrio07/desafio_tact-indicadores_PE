// Gera public/malha-pe.json a partir da malha municipal do IBGE baixada no Dia 1 (data/raw/ibge/malha_pe.geojson).
//
// Uso (só é preciso rodar de novo se a malha do IBGE mudar):  node scripts/preparar-malha.mjs
//
// O que muda em relação ao original:
// - coordenadas arredondadas em 3 casas (~100 m, invisível na escala do estado) e pontos repetidos removidos;
// - propriedades reduzidas ao código do município (`codarea`, 7 dígitos), que liga a malha aos dados da API;
// - Fernando de Noronha, a ~350 km da costa, é deslocado para perto do continente e ampliado. Sem isso,
//   o mapa teria que encolher o estado inteiro para caber a ilha. O dashboard avisa o deslocamento.

import { readFileSync, writeFileSync } from 'node:fs'

const ORIGEM = new URL('../../data/raw/ibge/malha_pe.geojson', import.meta.url)
const DESTINO = new URL('../public/malha-pe.json', import.meta.url)

const NORONHA = '2605459'
const NORONHA_NOVO_CENTRO = [-35.25, -6.95] // acima do litoral norte de PE, numa área vazia do mapa
const NORONHA_ESCALA = 4

const CASAS = 3
const arredondar = (n) => Number(n.toFixed(CASAS))

function aneis(geometria) {
  return geometria.type === 'Polygon' ? [geometria.coordinates] : geometria.coordinates
}

function simplificarAnel(anel) {
  const pontos = anel.map(([x, y]) => [arredondar(x), arredondar(y)])
  return pontos.filter((p, i) => i === 0 || p[0] !== pontos[i - 1][0] || p[1] !== pontos[i - 1][1])
}

function centro(poligonos) {
  const pontos = poligonos.flat(2)
  const media = (i) => pontos.reduce((soma, p) => soma + p[i], 0) / pontos.length
  return [media(0), media(1)]
}

function reposicionar(poligonos, novoCentro, escala) {
  const [cx, cy] = centro(poligonos)
  return poligonos.map((poligono) =>
    poligono.map((anel) =>
      anel.map(([x, y]) => [novoCentro[0] + (x - cx) * escala, novoCentro[1] + (y - cy) * escala]),
    ),
  )
}

const malha = JSON.parse(readFileSync(ORIGEM, 'utf8'))

const features = malha.features.map((feature) => {
  const codigo = feature.properties.codarea
  let poligonos = aneis(feature.geometry)
  if (codigo === NORONHA) {
    poligonos = reposicionar(poligonos, NORONHA_NOVO_CENTRO, NORONHA_ESCALA)
  }
  poligonos = poligonos.map((poligono) => poligono.map(simplificarAnel))
  return {
    type: 'Feature',
    properties: { codarea: codigo },
    geometry: { type: 'MultiPolygon', coordinates: poligonos },
  }
})

writeFileSync(DESTINO, JSON.stringify({ type: 'FeatureCollection', features }))
console.log(`${features.length} municípios gravados em public/malha-pe.json`)
