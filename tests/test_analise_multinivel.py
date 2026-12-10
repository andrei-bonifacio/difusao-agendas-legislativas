"""Datas do corpus e série mensal: ISO não pode trocar dia por mês."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legis.analise_multinivel import construir_series, preparar_registros


def escrever_mes(dados: Path, fontes: dict[str, list[dict]],
                 cobertura_camara: str = "completa",
                 texto_senado: bool = True) -> None:
    pasta = dados / "2019" / "01"
    pasta.mkdir(parents=True)
    manifesto = {
        "periodo": ["2019-01-01", "2019-01-31"],
        "cobertura_camara": cobertura_camara,
        "texto_senado": texto_senado,
        "fontes": {},
    }
    for fonte, registros in fontes.items():
        (pasta / f"{fonte}.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in registros),
            encoding="utf-8",
        )
        manifesto["fontes"][fonte] = {
            "status": "ok", "registros": len(registros),
            "com_texto_integral": len(registros), "com_resumo": len(registros),
            "arquivo": f"2019/01/{fonte}.jsonl",
        }
    (pasta / "manifesto.json").write_text(
        json.dumps(manifesto, ensure_ascii=False), encoding="utf-8")


class PrepararRegistrosTest(unittest.TestCase):
    def test_data_iso_nao_vira_outro_mes(self):
        with tempfile.TemporaryDirectory() as tmp:
            dados = Path(tmp)
            escrever_mes(dados, {"camara": [{
                "id_registro": "camara:1", "casa": "camara_deputados",
                "data_hora": "2019-01-10T10:00:00", "texto": "saúde pública",
            }]})
            registros, _ = preparar_registros(dados)
            self.assertEqual(registros.iloc[0]["mes"], "2019-01")

    def test_data_brasileira_dd_mm_aaaa(self):
        with tempfile.TemporaryDirectory() as tmp:
            dados = Path(tmp)
            escrever_mes(dados, {"almg": [{
                "id_registro": "almg:1", "casa": "almg",
                "data_hora": "10/01/2019", "resumo": "educação",
            }]})
            registros, _ = preparar_registros(dados)
            self.assertEqual(registros.iloc[0]["mes"], "2019-01")

    def test_data_invalida_e_descartada(self):
        with tempfile.TemporaryDirectory() as tmp:
            dados = Path(tmp)
            escrever_mes(dados, {"almg": [{
                "id_registro": "almg:1", "casa": "almg",
                "data_hora": "31/02/2019", "resumo": "educação",
            }]})
            registros, _ = preparar_registros(dados)
            self.assertTrue(registros.empty)


class SerieCmspTest(unittest.TestCase):
    def test_projeto_usa_o_mes_da_propria_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            dados = Path(tmp)
            projetos = [
                {"id_registro": f"cmsp:projeto:{i}", "id_externo": f"P{i}",
                 "casa": "cmsp", "ano": 2019, "resumo": "saúde",
                 "original": {"chave": f"P{i}", "tipo": "PL", "ano": 2019,
                              "data": data, "ementa": "saúde"}}
                for i, data in enumerate(
                    ("2019-01-10", "2019-02-10", "2019-03-10"), start=1)
            ]
            escrever_mes(dados, {"cmsp_projetos": projetos})
            registros, cobertura = preparar_registros(dados)
            serie = construir_series(registros, cobertura)
            meses = sorted(serie[serie.casa == "cmsp_proposicoes"].mes.unique())
            self.assertEqual(meses, ["2019-01", "2019-02", "2019-03"])

    def test_registro_repetido_nao_duplica_denominador(self):
        with tempfile.TemporaryDirectory() as tmp:
            dados = Path(tmp)
            registro = {
                "id_registro": "camara:1", "casa": "camara_deputados",
                "data_hora": "2019-01-10T10:00:00", "texto": "saúde",
            }
            escrever_mes(dados, {"camara": [registro]})
            pasta = dados / "2019" / "01"
            manifesto = json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))
            (pasta / "manifesto_camara.json").write_text(
                json.dumps(manifesto, ensure_ascii=False), encoding="utf-8")
            registros, cobertura = preparar_registros(dados)
            serie = construir_series(registros, cobertura)
            saude = serie[(serie.casa == "camara_deputados") & (serie.eixo == "saude")]
            self.assertEqual(int(saude.iloc[0]["total_registros"]), 1)


if __name__ == "__main__":
    unittest.main()
