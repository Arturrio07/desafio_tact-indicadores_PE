"""API: filtros, série, agregados (com o método de cálculo), ranking e o formato único de erro.

Base pequena e conhecida, montada pelo ORM: duas mesorregiões, três municípios e alguns fatos.
O catálogo de indicadores vem das migrations, como em produção.
"""

import pytest
from rest_framework.test import APIClient

from core.models import UF, Mesorregiao, Microrregiao, Municipio, Regiao
from indicadores.catalogo import INDICADORES
from indicadores.models import FatoIndicador, Fonte, Indicador
from ingestao.models import ExecucaoETL

pytestmark = pytest.mark.django_db

RECIFE, OLINDA, PETROLINA = 2611606, 2609600, 2611101
RMR, SAO_FRANCISCO = 2605, 2602


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def base():
    """Recife e Olinda na RMR; Petrolina no São Francisco."""
    Regiao.objects.create(codigo_ibge=2, sigla="NE", nome="Nordeste")
    UF.objects.create(codigo_ibge=26, sigla="PE", nome="Pernambuco", regiao_id=2)
    Mesorregiao.objects.create(codigo_ibge=RMR, nome="Metropolitana de Recife", uf_id=26)
    Mesorregiao.objects.create(codigo_ibge=SAO_FRANCISCO, nome="São Francisco Pernambucano", uf_id=26)
    Microrregiao.objects.create(codigo_ibge=26017, nome="Recife", mesorregiao_id=RMR)
    Microrregiao.objects.create(codigo_ibge=26008, nome="Petrolina", mesorregiao_id=SAO_FRANCISCO)
    Municipio.objects.create(codigo_ibge=RECIFE, nome="Recife", microrregiao_id=26017, area_km2=218.843)
    Municipio.objects.create(codigo_ibge=OLINDA, nome="Olinda", microrregiao_id=26017)
    Municipio.objects.create(codigo_ibge=PETROLINA, nome="Petrolina", microrregiao_id=26008)

    execucao = ExecucaoETL.objects.create(fonte=Fonte.objects.get(sigla="INEP"), arquivo="teste", hash_sha256="h")
    fatos = [
        # (município, indicador, ano, etapa, rede, valor, estimado)
        (RECIFE, "ideb", 2021, "AI", "PUBLICA", 4.9, False),
        (RECIFE, "ideb", 2023, "AI", "PUBLICA", 5.2, False),
        (RECIFE, "ideb", 2023, "AF", "PUBLICA", 4.4, False),
        (OLINDA, "ideb", 2023, "AI", "PUBLICA", 4.6, False),
        (PETROLINA, "ideb", 2023, "AI", "PUBLICA", 6.1, False),
        (RECIFE, "taxa_abandono", 2024, "EM", "PUBLICA", 3.0, False),
        (OLINDA, "taxa_abandono", 2024, "EM", "PUBLICA", 1.0, False),
        (PETROLINA, "taxa_abandono", 2024, "EM", "PUBLICA", 1.0, False),
        (RECIFE, "populacao", 2023, "GERAL", "TOTAL", 1_500_000, True),
        (OLINDA, "populacao", 2023, "GERAL", "TOTAL", 350_000, True),
        (PETROLINA, "populacao", 2023, "GERAL", "TOTAL", 390_000, True),
    ]
    ids = dict(Indicador.objects.values_list("codigo", "id"))
    FatoIndicador.objects.bulk_create(
        FatoIndicador(
            municipio_id=m, indicador_id=ids[i], ano=a, etapa=e, rede=r, valor=v, estimado=est, execucao=execucao
        )
        for m, i, a, e, r, v, est in fatos
    )


def _erro(resposta, status):
    assert resposta.status_code == status
    return resposta.json()["erro"]


# ---------------------------------------------------------------- municípios


def test_busca_de_municipio_ignora_acento_e_maiuscula(api, base):
    nomes = [m["nome"] for m in api.get("/api/municipios/?busca=OLÍNDA").json()["results"]]
    assert nomes == ["Olinda"]
    nomes = [m["nome"] for m in api.get("/api/municipios/?busca=2611").json()["results"]]
    assert sorted(nomes) == ["Petrolina", "Recife"]  # pelo início do código IBGE


def test_filtro_por_mesorregiao_e_uf(api, base):
    corpo = api.get(f"/api/municipios/?mesorregiao={RMR}&uf=pe").json()
    assert corpo["count"] == 2
    assert {m["nome"] for m in corpo["results"]} == {"Recife", "Olinda"}
    assert corpo["results"][0]["mesorregiao"] == {"codigo_ibge": RMR, "nome": "Metropolitana de Recife"}


def test_detalhe_do_municipio_traz_o_valor_mais_recente_de_cada_recorte(api, base):
    corpo = api.get(f"/api/municipios/{RECIFE}/").json()
    assert corpo["area_km2"] == 218.843
    ideb_ai = [v for v in corpo["ultimos_valores"] if v["indicador"] == "ideb" and v["etapa"] == "AI"]
    assert ideb_ai == [
        {"indicador": "ideb", "ano": 2023, "etapa": "AI", "rede": "PUBLICA", "valor": 5.2, "estimado": False}
    ]


def test_municipio_inexistente_responde_404_no_formato_unico(api, base):
    erro = _erro(api.get("/api/municipios/1234567/"), 404)
    assert erro["codigo"] == "nao_encontrado"
    assert erro["mensagem"] == "Não encontrado: /api/municipios/1234567/"


# ---------------------------------------------------------------- catálogo


def test_todo_indicador_do_catalogo_diz_como_e_calculado():
    """Pedido da avaliação: nenhum número sem origem. Cada indicador explica de onde vem o valor."""
    sem_calculo = [ind["codigo"] for ind in INDICADORES if not ind.get("calculo")]
    assert sem_calculo == []


def test_lista_de_indicadores_expoe_calculo_e_recortes(api, base):
    corpo = {ind["codigo"]: ind for ind in api.get("/api/indicadores/").json()}
    assert len(corpo) == len(INDICADORES)
    assert "interpolação linear" in corpo["populacao"]["calculo"]
    assert "÷ população" in corpo["pib_per_capita"]["calculo"]
    assert corpo["ideb"]["calculo"].startswith("Valor publicado pelo INEP, sem recálculo.")
    assert corpo["ideb"]["recortes"] == [
        {"etapa": "AF", "rede": "PUBLICA", "anos": [2023]},
        {"etapa": "AI", "rede": "PUBLICA", "anos": [2021, 2023]},
    ]
    assert corpo["pib_per_capita"]["recortes"] == []  # sem fatos na base de teste


def test_indicador_e_identificado_pelo_codigo(api, base):
    assert api.get("/api/indicadores/ideb/").json()["nome"] == "IDEB observado"
    _erro(api.get("/api/indicadores/nao_existe/"), 404)


# ---------------------------------------------------------------- série


def test_serie_do_municipio_em_ordem_de_ano(api, base):
    corpo = api.get(f"/api/indicadores/ideb/serie/?municipio={RECIFE}&etapa=AI").json()
    assert corpo["municipio"] == {"codigo_ibge": RECIFE, "nome": "Recife"}
    assert [(p["ano"], p["valor"]) for p in corpo["pontos"]] == [(2021, 4.9), (2023, 5.2)]


def test_serie_sem_municipio_ou_com_municipio_inexistente_responde_400(api, base):
    erro = _erro(api.get("/api/indicadores/ideb/serie/"), 400)
    assert "municipio" in erro["detalhes"]
    erro = _erro(api.get("/api/indicadores/ideb/serie/?municipio=1234567"), 400)
    assert erro["detalhes"] == {"municipio": ["município inexistente: 1234567"]}


# ---------------------------------------------------------------- agregados


def test_agregado_e_media_simples_e_informa_o_metodo_e_a_cobertura(api, base):
    corpo = api.get("/api/agregados/?indicador=ideb&ano=2023&etapa=AI").json()
    assert corpo["metodo"] == "MEDIA"
    assert "Não é o valor oficial" in corpo["descricao_metodo"]
    assert (corpo["etapa"], corpo["rede"], corpo["nivel"]) == ("AI", "PUBLICA", "mesorregiao")  # padrões
    rmr = next(r for r in corpo["resultados"] if r["codigo_ibge"] == RMR)
    # (5,2 + 4,6) / 2: Recife pesa o mesmo que Olinda, sem ponderar pela população
    assert rmr["valor"] == 4.9
    assert (rmr["minimo"], rmr["maximo"]) == (4.6, 5.2)
    assert (rmr["municipios_com_dado"], rmr["municipios_total"], rmr["estimados"]) == (2, 2, 0)


def test_agregado_de_populacao_e_soma_e_conta_os_estimados(api, base):
    corpo = api.get("/api/agregados/?indicador=populacao&ano=2023&nivel=uf").json()
    assert corpo["metodo"] == "SOMA"
    assert (corpo["etapa"], corpo["rede"]) == ("GERAL", "TOTAL")  # o único recorte do indicador
    [pe] = corpo["resultados"]
    assert (pe["nome"], pe["valor"], pe["estimados"]) == ("Pernambuco", 2_240_000, 3)


def test_agregado_sem_ano_devolve_a_serie_regional(api, base):
    corpo = api.get("/api/agregados/?indicador=ideb&etapa=AI&nivel=microrregiao").json()
    recife = [(r["ano"], r["valor"], r["municipios_com_dado"]) for r in corpo["resultados"] if r["nome"] == "Recife"]
    assert recife == [(2021, 4.9, 1), (2023, 4.9, 2)]


def test_agregado_pede_a_etapa_quando_o_indicador_tem_varias(api, base):
    erro = _erro(api.get("/api/agregados/?indicador=ideb&ano=2023"), 400)
    assert erro["detalhes"] == {"etapa": ["informe a etapa de ideb: AF, AI"]}
    erro = _erro(api.get("/api/agregados/?indicador=ideb&etapa=AI&nivel=bairro"), 400)
    assert "nivel" in erro["detalhes"]


# ---------------------------------------------------------------- ranking


def test_ranking_poe_os_melhores_primeiro_conforme_o_indicador(api, base):
    ideb = api.get("/api/ranking/?indicador=ideb&etapa=AI").json()
    assert (ideb["ano"], ideb["ordem"]) == (2023, "desc")  # último ano; maior é melhor
    assert [r["municipio"]["nome"] for r in ideb["resultados"]] == ["Petrolina", "Recife", "Olinda"]

    abandono = api.get("/api/ranking/?indicador=taxa_abandono&etapa=EM").json()
    assert abandono["ordem"] == "asc"  # menor é melhor
    # empate: Olinda e Petrolina dividem o 1º lugar, e Recife fica em 3º
    assert [(r["posicao"], r["municipio"]["nome"]) for r in abandono["resultados"]] == [
        (1, "Olinda"),
        (1, "Petrolina"),
        (3, "Recife"),
    ]


def test_ranking_com_limite_ordem_e_mesorregiao(api, base):
    corpo = api.get(f"/api/ranking/?indicador=ideb&etapa=AI&ano=2023&ordem=asc&limite=1&mesorregiao={RMR}").json()
    assert corpo["total"] == 2
    assert [(r["posicao"], r["municipio"]["nome"], r["mesorregiao"]) for r in corpo["resultados"]] == [
        (1, "Olinda", "Metropolitana de Recife")
    ]


def test_parametros_invalidos_listam_todos_os_erros(api, base):
    erro = _erro(api.get("/api/ranking/?indicador=xyz&ano=abc&limite=0"), 400)
    assert erro["codigo"] == "parametro_invalido"
    assert set(erro["detalhes"]) == {"indicador", "ano", "limite"}
    assert erro["detalhes"]["indicador"] == ["indicador inexistente: xyz"]


# ---------------------------------------------------------------- rotas e documentação


def test_rota_inexistente_da_api_responde_404_em_json(api, settings):
    settings.DEBUG = False
    erro = _erro(api.get("/api/nao-existe/"), 404)
    assert erro["mensagem"] == "Rota inexistente: /api/nao-existe/"


def test_swagger_e_schema_disponiveis(api):
    assert api.get("/api/docs/").status_code == 200
    schema = api.get("/api/schema/?format=json").json()
    assert {"/api/agregados/", "/api/ranking/", "/api/indicadores/{codigo}/serie/"} <= set(schema["paths"])


def test_schema_documenta_os_erros_no_formato_unico(api):
    schema = api.get("/api/schema/?format=json").json()
    assert "erro" in schema["components"]["schemas"]["Erro"]["properties"]

    ranking = schema["paths"]["/api/ranking/"]["get"]["responses"]
    assert {"200", "400", "404"} <= set(ranking)
    assert ranking["400"]["content"]["application/json"]["schema"] == {"$ref": "#/components/schemas/Erro"}

    # detalhe sem parâmetros na query: só pode dar 404
    detalhe = schema["paths"]["/api/municipios/{codigo_ibge}/"]["get"]["responses"]
    assert "404" in detalhe and "400" not in detalhe
