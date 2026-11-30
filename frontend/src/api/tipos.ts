// Tipos das respostas da API (backend/indicadores/serializers.py e backend/core/serializers.py).

export type Etapa = 'AI' | 'AF' | 'EM' | 'GERAL'
export type Rede = 'TOTAL' | 'PUBLICA' | 'MUNICIPAL' | 'ESTADUAL' | 'FEDERAL' | 'PRIVADA'
export type Nivel = 'mesorregiao' | 'microrregiao' | 'uf'

export interface Pagina<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface RecorteDisponivel {
  etapa: Etapa
  rede: Rede
  anos: number[]
}

export interface Indicador {
  codigo: string
  nome: string
  descricao: string
  /** como o valor é obtido: publicado pela fonte ou a fórmula aplicada no ETL */
  calculo: string
  unidade: string
  categoria: 'educacao' | 'demografia' | 'economia'
  /** null = neutro (população, PIB per capita) */
  maior_melhor: boolean | null
  casas_decimais: number
  agregacao: 'MEDIA' | 'SOMA'
  metodo_agregacao: string
  fonte: { sigla: string; nome: string; url: string }
  recortes: RecorteDisponivel[]
}

export interface Regiao {
  codigo_ibge: number
  nome: string
}

export interface Municipio extends Regiao {
  uf: string
  mesorregiao: Regiao
  microrregiao: Regiao
}

export interface ValorRecente {
  indicador: string
  ano: number
  etapa: Etapa
  rede: Rede
  valor: number
  estimado: boolean
}

export interface MunicipioDetalhe extends Municipio {
  area_km2: number | null
  ultimos_valores: ValorRecente[]
}

export interface PontoSerie {
  ano: number
  etapa: Etapa
  rede: Rede
  valor: number
  estimado: boolean
}

export interface RespostaSerie {
  indicador: string
  municipio: Regiao
  pontos: PontoSerie[]
}

export interface Agregado extends Regiao {
  ano: number
  valor: number
  minimo: number
  maximo: number
  municipios_com_dado: number
  municipios_total: number
  estimados: number
}

export interface RespostaAgregados {
  indicador: string
  nivel: Nivel
  etapa: Etapa
  rede: Rede
  ano: number | null
  metodo: 'MEDIA' | 'SOMA'
  descricao_metodo: string
  resultados: Agregado[]
}

export interface ItemRanking {
  posicao: number
  municipio: Regiao
  mesorregiao: string
  valor: number
  estimado: boolean
}

export interface RespostaRanking {
  indicador: string
  ano: number | null
  etapa: Etapa
  rede: Rede
  ordem: 'asc' | 'desc'
  total: number
  resultados: ItemRanking[]
}

/** Formato único de erro da API (backend/core/api.py). */
export interface ErroApi {
  erro: { status: number; codigo: string; mensagem: string; detalhes?: Record<string, string[]> }
}
