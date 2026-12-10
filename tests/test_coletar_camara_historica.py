"""Tabela de cobertura reconstruída a partir dos meses gravados, sem rede."""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest

from legis.corpus_multinivel import coletar_mes_camara, resumo_mes_camara

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "coletar_camara_historica.py"


class ClienteFalso:
    def json(self, url: str, parametros: dict | None = None) -> dict:
        if url.endswith("/discursos"):
            deputado_id = int(url.rstrip("/").rsplit("/", 2)[1])
            return {"dados": [{
                "dataHoraInicio": "2025-01-10T10:00:00",
                "sumario": "Fala",
                "transcricao": "Texto",
                "idEvento": deputado_id,
            }]}
        return {"dados": [{"id": 1, "nome": "Ana", "siglaUf": "SP"}]}


class TabelaCoberturaTest(unittest.TestCase):
    def test_reconstroi_tabela_dos_meses_existentes(self):
        with tempfile.TemporaryDirectory() as tmp:
            saida = Path(tmp)
            for mes in (1, 2):
                coletar_mes_camara(ClienteFalso(), 2025, mes, saida)

            resultado = subprocess.run(
                [sys.executable, str(SCRIPT), "--inicio", "2025-01",
                 "--fim", "2025-02", "--tabela-somente", "--saida", str(saida)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            self.assertIn("TABELA_CAMARA", resultado.stdout)

            with (saida / "cobertura_camara.csv").open(encoding="utf-8") as arquivo:
                linhas = list(csv.DictReader(arquivo))
            self.assertEqual([linha["mes"] for linha in linhas], ["1", "2"])
            self.assertTrue(all(linha["completo"] == "True" for linha in linhas))
            self.assertTrue(all(linha["esperados"] == "1" for linha in linhas))

    def test_jsonl_apagado_nao_continua_completo(self):
        with tempfile.TemporaryDirectory() as tmp:
            saida = Path(tmp)
            coletar_mes_camara(ClienteFalso(), 2025, 1, saida)
            (saida / "2025" / "01" / "camara.jsonl").unlink()

            resultado = subprocess.run(
                [sys.executable, str(SCRIPT), "--inicio", "2025-01",
                 "--fim", "2025-01", "--tabela-somente", "--saida", str(saida)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            with (saida / "cobertura_camara.csv").open(encoding="utf-8") as arquivo:
                linha = next(csv.DictReader(arquivo))
            self.assertEqual(linha["completo"], "False")
            self.assertEqual(linha["discursos"], "")
            self.assertEqual(linha["status"], "erro")

    def test_falha_da_coleta_vence_manifesto_ausente(self):
        from importlib import util as importlib_util

        especificacao = importlib_util.spec_from_file_location(
            "coletar_camara_historica", SCRIPT)
        modulo = importlib_util.module_from_spec(especificacao)
        especificacao.loader.exec_module(modulo)

        with tempfile.TemporaryDirectory() as tmp:
            linha = modulo.linha_mes(Path(tmp), 2025, 4, falhou=True)
            self.assertEqual(linha["status"], "erro")
            self.assertEqual(linha["completo"], False)

    def test_contagem_vem_do_jsonl_e_nao_do_manifesto(self):
        with tempfile.TemporaryDirectory() as tmp:
            saida = Path(tmp)
            coletar_mes_camara(ClienteFalso(), 2025, 1, saida)
            pasta = saida / "2025" / "01"
            with (pasta / "camara.jsonl").open("a", encoding="utf-8") as arquivo:
                arquivo.write('{"id_registro": "extra", "texto": "Fala extra"}\n')

            resumo = resumo_mes_camara(pasta)
            self.assertEqual(resumo["discursos"], 2)
            self.assertEqual(resumo["textos_integrais"], 2)

    def test_manifesto_com_erro_vence_os_arquivos_antigos(self):
        with tempfile.TemporaryDirectory() as tmp:
            saida = Path(tmp)
            coletar_mes_camara(ClienteFalso(), 2025, 1, saida)
            pasta = saida / "2025" / "01"
            manifesto = json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))
            manifesto["cobertura_camara"] = "completa"
            manifesto["fontes"]["camara"] = {"status": "erro", "tipo": "HTTPError"}
            (pasta / "manifesto.json").write_text(
                json.dumps(manifesto, ensure_ascii=False), encoding="utf-8")

            resumo = resumo_mes_camara(pasta)
            self.assertEqual(resumo["status"], "erro")
            self.assertFalse(resumo["completo"])

            resultado = subprocess.run(
                [sys.executable, str(SCRIPT), "--inicio", "2025-01",
                 "--fim", "2025-01", "--tabela-somente", "--saida", str(saida)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            with (saida / "cobertura_camara.csv").open(encoding="utf-8") as arquivo:
                linha = next(csv.DictReader(arquivo))
            self.assertEqual(linha["status"], "erro")
            self.assertEqual(linha["completo"], "False")

    def test_mes_ausente_ficheiros_nao_inventa_contagem(self):
        with tempfile.TemporaryDirectory() as tmp:
            saida = Path(tmp)
            resultado = subprocess.run(
                [sys.executable, str(SCRIPT), "--inicio", "2025-03",
                 "--fim", "2025-03", "--tabela-somente", "--saida", str(saida)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            with (saida / "cobertura_camara.csv").open(encoding="utf-8") as arquivo:
                linha = next(csv.DictReader(arquivo))
            self.assertEqual(linha["esperados"], "")
            self.assertEqual(linha["completo"], "False")


if __name__ == "__main__":
    unittest.main()
