"""Leitura das planilhas do INEP com um arquivo sintético que reproduz os problemas dos arquivos reais."""

import io
import zipfile

import pandas as pd
import pytest

from ingestao.transform.inep import ErroLayout, transformar_ideb

RECIFE, OLINDA, SAO_PAULO = 2611606, 2609600, 3550308


def _zip_xlsx(tmp_path, linhas, nome="ideb.zip"):
    """Grava `linhas` (lista de listas, sem cabeçalho do pandas) num .xlsx dentro de um .zip, como o INEP."""
    planilha = io.BytesIO()
    pd.DataFrame(linhas).to_excel(planilha, header=False, index=False)
    caminho = tmp_path / nome
    with zipfile.ZipFile(caminho, "w") as z:
        z.writestr("planilha.xlsx", planilha.getvalue())
    return caminho


CABECALHO = ["SG_UF", "CO_MUNICIPIO", "NO_MUNICIPIO", "REDE", "VL_OBSERVADO_2021", "VL_OBSERVADO_2023"]


def test_ideb_trata_cabecalho_marcadores_rodape_e_duplicatas(tmp_path):
    caminho = _zip_xlsx(tmp_path, [
        ["Índice de Desenvolvimento da Educação Básica - 2023", None, None, None, None, None],  # título
        [None, None, None, None, "IDEB observado", None],                                        # cabeçalho mesclado
        CABECALHO,                                                                               # nomes técnicos
        ["PE", str(RECIFE), "Recife", "Pública", "4,9", "5.2"],        # vírgula decimal
        ["PE", str(OLINDA), "Olinda", "Municipal", "-", "ND"],         # dois marcadores de ausência
        ["PE", str(OLINDA), "Olinda", "Comunitária", "5.0", "5.1"],    # rede desconhecida
        ["PE", str(RECIFE), "Recife", "Pública", "4,9", "5.2"],        # linha duplicada
        ["SP", str(SAO_PAULO), "São Paulo", "Pública", "6.0", "6.1"],  # outra UF: fora do recorte
        ["Fonte: MEC/Inep.", None, None, None, None, None],            # nota de rodapé
    ])

    r = transformar_ideb(caminho, "AI", municipios_validos={RECIFE, OLINDA})

    fatos = {(f.municipio_id, f.ano): f.valor for f in r.fatos.itertuples()}
    assert fatos == {(RECIFE, 2021): 4.9, (RECIFE, 2023): 5.2}
    assert set(r.fatos["rede"]) == {"PUBLICA"} and set(r.fatos["etapa"]) == {"AI"}
    assert r.ausentes == 2
    assert r.duplicatas_removidas == 2  # os dois anos da linha repetida
    assert sorted(rej["motivo"] for rej in r.rejeitados) == [
        "duplicata da chave natural", "duplicata da chave natural", "rede desconhecida: 'Comunitária'",
    ]
    assert r.linhas_lidas == 4  # só as linhas de PE (SP e rodapé ficam de fora sem virar rejeição)


def test_planilha_sem_cabecalho_tecnico_falha_inteira(tmp_path):
    caminho = _zip_xlsx(tmp_path, [["Título", None, None], ["PE", RECIFE, "Recife"]])
    with pytest.raises(ErroLayout, match="CO_MUNICIPIO"):
        transformar_ideb(caminho, "AI")
