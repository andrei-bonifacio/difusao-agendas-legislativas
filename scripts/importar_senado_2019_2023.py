"""Importa corpus derivado de dados oficiais (Senado 2019–2023), com SHA-256.

O corpus original está em https://huggingface.co/datasets/fabriciosantana/
discursos-senado-legislatura-56, v1.1.1. O usuário do corpus deve atribuir
à fonte Senado Federal e ao organizador. Não substituir o dataset sem versionar.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legis.corpus_multinivel import salvar_jsonl

URL = ("https://huggingface.co/datasets/fabriciosantana/"
       "discursos-senado-legislatura-56/resolve/main/data/full/"
       "discursos_2019-02-01_2023-01-31.parquet")
EXPECTED_SHA256 = "e09cfc4793e5394be440906320c7d3008cda5a52b90bbc85bf47446362406af1"


def baixar(destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists() and hashlib.sha256(destino.read_bytes()).hexdigest() == EXPECTED_SHA256:
        return
    req = urllib.request.Request(URL, headers={"User-Agent": "PesquisaAgendasLegislativas/1.0"})
    temporario = destino.with_suffix(".part")
    with urllib.request.urlopen(req, timeout=90) as resposta, temporario.open("wb") as fp:
        total = 0
        while True:
            bloco = resposta.read(1024 * 1024)
            if not bloco:
                break
            total += len(bloco)
            if total > 400 * 1024 * 1024:
                raise ValueError("Arquivo excedeu limite de 400 MiB; abortado")
            fp.write(bloco)
    soma = hashlib.sha256(temporario.read_bytes()).hexdigest()
    if soma != EXPECTED_SHA256:
        raise ValueError(f"SHA256 diferente do manifesto oficial: {soma}")
    temporario.replace(destino)


def normalizar_linha(r: dict) -> dict:
    codigo = r.get("CodigoPronunciamento")
    if codigo is None:
        raise ValueError("Sem Código de Pronunciamento")
    texto = r.get("TextoDiscursoIntegral")
    resumo = r.get("Resumo")
    data = r.get("Data")
    if data is None:
        raise ValueError("Sem data")
    # Pandas NaN e NA são tratados no chamador.
    return {
        "id_registro": "senado:" + str(codigo),
        "id_externo": str(codigo),
        "casa": "senado", "esfera": "federal",
        "id_orador": str(r.get("CodigoParlamentar")) if r.get("CodigoParlamentar") is not None else None,
        "nome_orador": r.get("NomeAutor"),
        "partido": r.get("Partido"),
        "uf": r.get("UF"),
        "data_hora": str(data)[:10],
        "texto": str(texto) if texto is not None else None,
        "resumo": str(resumo) if resumo is not None else None,
        "qualidade_texto": "integral_fonte_oficial_derivada"
                           if texto is not None else "resumo_apenas",
        "url_fonte": f"https://legis.senado.leg.br/dadosabertos/discurso/texto-integral/{codigo}",
        "tipo_registro": "pronunciamento",
        "proveniencia": {
            "dataset": URL, "versao": "v1.1.1",
            "sha256": EXPECTED_SHA256, "fonte_primaria": "Senado Federal",
        },
    }


def main():
    import pandas as pd
    base = ROOT / "data/raw/senado_56.parquet"
    baixar(base)
    df = pd.read_parquet(base).astype(object)
    df = df.where(pd.notna(df), None)
    por_mes = defaultdict(list)
    vistos = set()
    for r in df.to_dict(orient="records"):
        reg = normalizar_linha(r)
        if reg["id_registro"] in vistos:
            raise ValueError("Duplicata de ID encontrada no corpus importado")
        vistos.add(reg["id_registro"])
        if reg["texto"] is None and reg["resumo"] is None:
            continue
        mes = reg["data_hora"][:7]
        if mes < "2019-02" or mes > "2023-01":
            raise ValueError("Data fora do período documentado no dataset")
        por_mes[mes].append(reg)
    destino = ROOT / "data/multinivel"
    for mes, registros in sorted(por_mes.items()):
        ano, numero = mes.split("-")
        pasta = destino / ano / numero
        pasta.mkdir(parents=True, exist_ok=True)
        salvar_jsonl(pasta / "senado.jsonl", registros)
        manifest_path = pasta / "manifesto_senado.json"
        antigo = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        antigo["periodo"] = [mes + "-01", mes + "-28"]
        antigo["data_extracao"] = datetime.now(timezone.utc).isoformat()
        antigo.setdefault("fontes", {})["senado"] = {
            "status": "ok", "registros": len(registros),
            "com_texto_integral": sum(bool(r["texto"]) for r in registros),
            "com_resumo": sum(bool(r["resumo"]) for r in registros),
            "arquivo": f"{ano}/{numero}/senado.jsonl",
            "proveniencia": "HuggingFace corpus derivado, SHA256 verificado",
        }
        antigo["cobertura_camara"] = antigo.get("cobertura_camara", "não informada")
        antigo["texto_senado"] = True
        manifest_path.write_text(json.dumps(antigo, ensure_ascii=False, indent=2), encoding="utf-8")
    print("SENADO_BULK", json.dumps({
        "registros": len(vistos), "meses": len(por_mes),
        "integros": sum(bool(r["texto"]) for bloco in por_mes.values() for r in bloco),
        "proveniencia": URL,
    }, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
