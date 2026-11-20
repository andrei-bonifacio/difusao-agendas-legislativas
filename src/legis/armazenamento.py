"""Armazenamento auditável em JSONL com deduplicação e escrita atômica."""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import tempfile

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None

from legis.normalizacao import CAMPOS


def ler_jsonl(caminho: str | Path) -> list[dict]:
    arquivo = Path(caminho)
    if not arquivo.exists():
        return []
    registros = []
    with arquivo.open(encoding="utf-8") as fp:
        for numero, linha in enumerate(fp, 1):
            if linha.strip():
                try:
                    registros.append(json.loads(linha))
                except json.JSONDecodeError as exc:
                    raise ValueError(f"JSONL inválido {arquivo}:{numero}") from exc
    return registros


def _travar(arquivo) -> None:
    if fcntl is not None:
        fcntl.flock(arquivo.fileno(), fcntl.LOCK_EX)
        return
    import msvcrt  # pragma: no cover - Windows
    arquivo.seek(0)
    msvcrt.locking(arquivo.fileno(), msvcrt.LK_LOCK, 1)


def _destravar(arquivo) -> None:
    if fcntl is not None:
        fcntl.flock(arquivo.fileno(), fcntl.LOCK_UN)
        return
    import msvcrt  # pragma: no cover - Windows
    arquivo.seek(0)
    msvcrt.locking(arquivo.fileno(), msvcrt.LK_UNLCK, 1)


@contextmanager
def _trava_exclusiva(caminho: str | Path):
    trava = Path(str(caminho) + ".lock")
    trava.parent.mkdir(parents=True, exist_ok=True)
    with trava.open("a+b") as arquivo:
        arquivo.seek(0, os.SEEK_END)
        if arquivo.tell() == 0:
            arquivo.write(b"\0")
            arquivo.flush()
        arquivo.seek(0)
        _travar(arquivo)
        try:
            yield
        finally:
            try:
                _destravar(arquivo)
            except OSError:
                pass


def salvar_incremental(caminho: str | Path, novos: list[dict]) -> dict:
    destino = Path(caminho)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with _trava_exclusiva(destino):
        anteriores = ler_jsonl(destino)
        por_id: dict[str, dict] = {}
        for item in anteriores + novos:
            codigo = item.get("id_registro")
            if not codigo:
                raise ValueError("Registro sem id_registro")
            faltantes = set(CAMPOS) - set(item)
            if faltantes:
                raise ValueError("Campos ausentes: " + ", ".join(sorted(faltantes)))
            antigo = por_id.get(codigo)
            if antigo is None or (
                not antigo.get("texto") and item.get("texto")
            ):
                por_id[codigo] = item
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=destino.parent, suffix=".tmp", delete=False) as fp:
            temporario = Path(fp.name)
            for codigo in sorted(por_id):
                fp.write(json.dumps(por_id[codigo], ensure_ascii=False, default=str) + "\n")
        os.replace(temporario, destino)
    return {
        "arquivo": str(destino),
        "antes": len(anteriores),
        "recebidos": len(novos),
        "total_unico": len(por_id),
    }


def auditar(registros: list[dict]) -> dict:
    ids = [r.get("id_registro") for r in registros]
    return {
        "total_linhas": len(registros),
        "ids_unicos": len(set(ids)),
        "duplicatas": len(ids) - len(set(ids)),
        "sem_data": sum(not r.get("data_hora") for r in registros),
        "sem_orador": sum(not (r.get("id_orador") or r.get("nome_orador")) for r in registros),
        "sem_fonte_url": sum(not r.get("url_fonte") for r in registros),
        "sem_texto_integral": sum(not r.get("texto") for r in registros),
        "sem_resumo_e_texto": sum(not (r.get("texto") or r.get("resumo")) for r in registros),
        "fontes": {f: sum(r.get("fonte") == f for r in registros) for f in sorted({r.get("fonte") for r in registros})},
        "qualidade_texto": {q: sum(r.get("qualidade_texto") == q for r in registros) for q in sorted({r.get("qualidade_texto") for r in registros})},
    }
