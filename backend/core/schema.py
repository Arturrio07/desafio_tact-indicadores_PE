"""Documentação dos erros no Swagger.

O drf-spectacular documenta sozinho as respostas de sucesso, mas não sabe que `core.api.tratar_excecao` reescreve
os erros num formato único. Este hook roda depois de gerado o schema e acrescenta, em cada rota da API:

- 404 (recurso ou rota inexistente), em todas;
- 400 (parâmetro inválido), nas que recebem parâmetros na query string.
"""

ROTAS_FORA = {"/api/schema/"}  # o próprio documento OpenAPI não tem erros a documentar

SCHEMA_ERRO = {
    "type": "object",
    "description": "Formato único de erro da API (400, 404 e demais códigos).",
    "properties": {
        "erro": {
            "type": "object",
            "properties": {
                "status": {"type": "integer", "description": "código HTTP, repetido no corpo"},
                "codigo": {
                    "type": "string",
                    "enum": ["parametro_invalido", "nao_encontrado", "metodo_nao_permitido", "erro"],
                },
                "mensagem": {"type": "string"},
                "detalhes": {
                    "type": "object",
                    "description": "Só nos erros de validação: campo → lista de mensagens.",
                    "additionalProperties": {"type": "array", "items": {"type": "string"}},
                },
            },
            "required": ["status", "codigo", "mensagem"],
        }
    },
    "required": ["erro"],
}

EXEMPLO_400 = {
    "erro": {
        "status": 400,
        "codigo": "parametro_invalido",
        "mensagem": "Parâmetros inválidos.",
        "detalhes": {"etapa": ["informe a etapa de ideb: AF, AI, EM"]},
    }
}
EXEMPLO_404 = {"erro": {"status": 404, "codigo": "nao_encontrado", "mensagem": "Não encontrado: /api/municipios/1/"}}


def _resposta_erro(descricao: str, exemplo: dict) -> dict:
    return {
        "description": descricao,
        "content": {
            "application/json": {"schema": {"$ref": "#/components/schemas/Erro"}, "example": exemplo},
        },
    }


def documentar_erros(result, generator, request, public):
    """POSTPROCESSING_HOOK do drf-spectacular: acrescenta o schema `Erro` e as respostas 400/404."""
    result.setdefault("components", {}).setdefault("schemas", {})["Erro"] = SCHEMA_ERRO

    for caminho, operacoes in result.get("paths", {}).items():
        if caminho in ROTAS_FORA:
            continue
        for operacao in operacoes.values():
            respostas = operacao.setdefault("responses", {})
            tem_query = any(p.get("in") == "query" for p in operacao.get("parameters", []))
            if tem_query:
                respostas.setdefault("400", _resposta_erro("Parâmetro inválido", EXEMPLO_400))
            respostas.setdefault("404", _resposta_erro("Não encontrado", EXEMPLO_404))
    return result
