// Como cada número do dashboard é obtido. Atende à orientação da avaliação: nenhum indicador inventado, e
// todo valor calculado no projeto mostra a conta. O texto de cada indicador vem do catálogo (API).

import { useIndicadores } from '../api/consultas'
import { Cartao } from '../componentes/Cartao'
import { Carregando, Falha } from '../componentes/Estado'

export function Metodologia() {
  const indicadores = useIndicadores()

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">Metodologia</h1>
        <p className="mt-1 text-sm text-texto-2">
          Todos os indicadores são oficiais, do INEP e do IBGE. Nenhum indicador foi criado pelo projeto.
          Quando um valor é calculado aqui, a conta aparece abaixo e o valor é marcado como “estimado” onde
          depende de estimativa.
        </p>
      </div>

      <Cartao titulo="Indicadores">
        {indicadores.isPending && <Carregando />}
        {indicadores.isError && <Falha erro={indicadores.error} />}
        <dl className="divide-y divide-borda">
          {indicadores.data?.map((indicador) => (
            <div key={indicador.codigo} className="py-3 first:pt-0 last:pb-0">
              <dt className="font-medium">
                {indicador.nome}{' '}
                <span className="text-xs font-normal text-texto-2">
                  · {indicador.fonte.sigla} · {indicador.unidade}
                </span>
              </dt>
              <dd className="mt-1 text-sm">{indicador.calculo}</dd>
              <dd className="mt-1 text-sm text-texto-2">{indicador.descricao}</dd>
            </div>
          ))}
        </dl>
      </Cartao>

      <Cartao titulo="Médias por região e de Pernambuco">
        <div className="space-y-2 text-sm">
          <p>
            Os valores por mesorregião e a “média dos municípios” de Pernambuco são <b>médias simples</b> dos
            municípios que têm dado: cada município pesa 1, seja Recife ou um município de 3 mil habitantes.
            Na população, o agregado é a <b>soma</b>.
          </p>
          <p className="text-texto-2">
            Por isso a média de PE não é o IDEB oficial do estado: o INEP calcula o índice estadual a partir
            dos alunos, não dos municípios. A média simples responde a outra pergunta, “como está o município
            típico da região”, que é a do projeto. Cada agregado informa quantos municípios entraram na conta.
          </p>
        </div>
      </Cartao>

      <Cartao titulo="Leitura com cuidado">
        <ul className="list-disc space-y-1.5 pl-5 text-sm">
          <li>
            2020 e 2021: a progressão continuada da pandemia inflou a aprovação, e o SAEB de 2021 teve menos
            participantes. Esses anos não se comparam diretamente com os demais.
          </li>
          <li>
            População: a queda entre 2021 e 2022 vem da troca da projeção (base Censo 2010) pela contagem do
            Censo 2022, não de uma perda real de moradores.
          </li>
          <li>PIB per capita mede a produção do município, não a renda das famílias.</li>
          <li>
            Ensino médio é oferecido quase só pela rede estadual: na rede municipal, poucos municípios têm
            dado.
          </li>
        </ul>
      </Cartao>

      <p className="text-sm text-texto-2">
        Os mesmos dados estão disponíveis pela API, documentada em{' '}
        <a href="/api/docs/" className="underline hover:text-destaque">
          /api/docs/
        </a>
        .
      </p>
    </div>
  )
}
