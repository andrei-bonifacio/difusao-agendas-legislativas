"""Diagnóstico seguro: mostra somente nomes e tipos de campos oficiais, não os discursos."""
from __future__ import annotations

import json
from pathlib import Path
import sys

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from legis.coleta.rede import ClienteHTTP
from legis.coleta.senado import registros_pronunciamentos


def estrutura(obj, profundidade=2):
    if isinstance(obj, dict):
        return {str(k): (estrutura(v, profundidade - 1) if profundidade > 0 else type(v).__name__)
                for k, v in list(obj.items())[:30]}
    if isinstance(obj, list):
        return [estrutura(obj[0], profundidade)] if obj else []
    return type(obj).__name__


def main():
    cliente = ClienteHTTP(intervalo=1.5)
    consulta = cliente.json("https://dadosabertos.camara.leg.br/api/v2/deputados/62881/discursos",
                            {"dataInicio": "2025-03-01", "dataFim": "2025-03-31", "itens": 1})
    itens = consulta.get("dados", [])
    print("CAMARA CAMPOS", json.dumps(estrutura(itens[0]) if itens else {}, ensure_ascii=False))
    if itens:
        raw = itens[0].get("transcricao") or ""
        print("CAMARA TAMANHO TRANSCRICAO", len(raw))
        from legis.normalizacao import decodificar_rtf_base64
        import base64
        print("CAMARA PREFIXO CODIFICADO", repr(raw[:40]))
        try:
            decoded = base64.b64decode(raw, validate=False)
            print("CAMARA CABECALHO DECODIFICADO", repr(decoded[:35]))
        except Exception as exc:
            print("CAMARA ERRO BASE64", type(exc).__name__, str(exc))
        convertido, status = decodificar_rtf_base64(raw)
        print("CAMARA STATUS CONVERSAO", status, "CARACTERES", len(convertido or ""))
    consulta = cliente.json("https://legis.senado.leg.br/dadosabertos/plenario/lista/discursos/20250312/20250312.json")
    print("SENADO ESTRUTURA", json.dumps(estrutura(consulta, 3), ensure_ascii=False)[:6000])
    regs = registros_pronunciamentos(consulta)
    print("SENADO REGISTROS", len(regs))
    if regs:
        print("SENADO CAMPOS REGISTRO", json.dumps(estrutura(regs[0], 2), ensure_ascii=False)[:4000])


if __name__ == "__main__":
    main()
