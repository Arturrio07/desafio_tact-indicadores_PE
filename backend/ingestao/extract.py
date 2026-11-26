"""Extract: baixa os arquivos oficiais para o cache local e calcula o hash de cada entrada."""

import hashlib
import logging
from pathlib import Path

import requests

from .fontes import Arquivo, Entrada

logger = logging.getLogger(__name__)

TIMEOUT_SEGUNDOS = 600
TAMANHO_BLOCO = 1 << 20


class ErroDownload(Exception):
    pass


def baixar(arquivo: Arquivo, raw_dir: Path, atualizar: bool = False) -> Path:
    """Devolve o caminho local do arquivo, baixando-o se ainda não estiver no cache (ou se `atualizar`).

    O download vai para um arquivo temporário e só substitui o cache quando termina, para que uma
    interrupção no meio não deixe um arquivo pela metade que pareça válido.
    """
    caminho = raw_dir / arquivo.destino
    if caminho.exists() and not atualizar:
        logger.debug("cache: %s", caminho.name)
        return caminho

    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(caminho.suffix + ".parcial")
    logger.info("baixando %s", arquivo.url)
    try:
        with requests.get(arquivo.url, stream=True, timeout=TIMEOUT_SEGUNDOS) as resposta:
            resposta.raise_for_status()
            with temporario.open("wb") as saida:
                for bloco in resposta.iter_content(TAMANHO_BLOCO):
                    saida.write(bloco)
    except requests.RequestException as erro:
        temporario.unlink(missing_ok=True)
        raise ErroDownload(f"falha ao baixar {arquivo.url}: {erro}") from erro

    if temporario.stat().st_size == 0:
        temporario.unlink()
        raise ErroDownload(f"arquivo vazio: {arquivo.url}")
    temporario.replace(caminho)
    return caminho


def sha256_arquivo(caminho: Path) -> str:
    h = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(TAMANHO_BLOCO), b""):
            h.update(bloco)
    return h.hexdigest()


def extrair(entrada: Entrada, raw_dir: Path, atualizar: bool = False) -> tuple[dict[str, Path], str]:
    """Garante todos os arquivos da entrada no cache e devolve (papel → caminho, hash da entrada).

    O hash da entrada combina os hashes dos arquivos em ordem fixa: muda se qualquer um deles mudar.
    """
    caminhos = {papel: baixar(arq, raw_dir, atualizar) for papel, arq in entrada.arquivos.items()}
    if len(caminhos) == 1:
        return caminhos, sha256_arquivo(next(iter(caminhos.values())))
    combinado = hashlib.sha256()
    for papel in sorted(caminhos):
        combinado.update(f"{papel}:{sha256_arquivo(caminhos[papel])}\n".encode())
    return caminhos, combinado.hexdigest()
