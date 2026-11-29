"""Peças comuns a toda a API: o formato único de erro, a validação da query string e a paginação.

Todo erro da API sai no mesmo formato, seja 400 (parâmetro inválido), 404 (recurso ou rota inexistente)
ou outro código:

    {"erro": {"status": 400, "codigo": "parametro_invalido", "mensagem": "...", "detalhes": {"ano": ["..."]}}}

`detalhes` só aparece quando há algo campo a campo para mostrar.
"""

from django.http import Http404, JsonResponse
from django.views.defaults import page_not_found
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.views import exception_handler

CODIGOS_ERRO = {
    status.HTTP_400_BAD_REQUEST: "parametro_invalido",
    status.HTTP_404_NOT_FOUND: "nao_encontrado",
    status.HTTP_405_METHOD_NOT_ALLOWED: "metodo_nao_permitido",
}


def corpo_erro(status_http: int, mensagem: str, detalhes=None) -> dict:
    erro = {"status": status_http, "codigo": CODIGOS_ERRO.get(status_http, "erro"), "mensagem": mensagem}
    if detalhes:
        erro["detalhes"] = detalhes
    return {"erro": erro}


def tratar_excecao(exc, context):
    """EXCEPTION_HANDLER do DRF: deixa o DRF montar a resposta e reescreve o corpo no formato único."""
    resposta = exception_handler(exc, context)
    if resposta is None:
        return None  # erro inesperado: segue como 500 do Django, com traceback no log

    if isinstance(exc, ValidationError):
        resposta.data = corpo_erro(resposta.status_code, "Parâmetros inválidos.", detalhes=resposta.data)
    elif isinstance(exc, Http404):
        # a mensagem do Django vem em inglês e com o nome do model ("No Indicador matches...")
        resposta.data = corpo_erro(resposta.status_code, f"Não encontrado: {context['request'].path}")
    else:
        resposta.data = corpo_erro(resposta.status_code, str(resposta.data.get("detail", exc)))
    return resposta


def rota_inexistente(request, exception=None):
    """handler404 do Django: uma URL de /api/ que não casa com nenhuma rota também responde no formato único.

    Fora de /api/ (admin), segue a página padrão. Com DEBUG=True o Django mostra a própria página de debug.
    """
    if not request.path.startswith("/api/"):
        return page_not_found(request, exception)
    return JsonResponse(corpo_erro(404, f"Rota inexistente: {request.path}"), status=404)


class Paginacao(PageNumberPagination):
    """50 itens por página; `?tamanho=` muda isso até 500 (os 185 municípios de PE cabem numa página)."""

    page_size = 50
    page_query_param = "pagina"
    page_size_query_param = "tamanho"
    max_page_size = 500


def validar_parametros(serializer_class, request) -> dict:
    """Valida a query string com um serializer. Parâmetro inválido levanta ValidationError (400)."""
    parametros = serializer_class(data=request.query_params)
    parametros.is_valid(raise_exception=True)
    return parametros.validated_data
