"""O ponto de entrada único reproduz 630 linhas e não muda entre execuções."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "rodar_analises_multinivel.py"
ARQUIVOS = (
    "TODAS_AS_630_ESPECIFICACOES.csv",
    "cobertura_fontes.csv",
    "atencao_instituicoes_temas.csv",
    "MANIFESTO_REPRODUCAO.json",
    "RELATORIO_INTEGRAL.md",
    "resumo.json",
)


def executar(dados: Path, saida: Path) -> None:
    resultado = subprocess.run(
        [sys.executable, str(SCRIPT), "--dados", str(dados), "--saida", str(saida)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    if resultado.returncode != 0:
        raise AssertionError(resultado.stdout + resultado.stderr)


def instantaneo(saida: Path) -> dict[str, bytes]:
    return {nome: (saida / nome).read_bytes() for nome in ARQUIVOS}


def escrever_fixture(dados: Path) -> list[str]:
    pasta = dados / "2025" / "03"
    pasta.mkdir(parents=True)
    registros = [
        {"id_registro": "camara_deputados:1", "fonte": "camara_deputados",
         "casa": "camara_deputados", "data_hora": "2025-03-04T10:00:00",
         "tipo_registro": "pronunciamento", "texto": "saúde pública e vacina",
         "resumo": "saúde", "id_externo": "1"},
        {"id_registro": "camara_deputados:2", "fonte": "camara_deputados",
         "casa": "camara_deputados", "data_hora": "2025-03-05T10:00:00",
         "tipo_registro": "pronunciamento", "texto": "educação e escola",
         "resumo": "educação", "id_externo": "2"},
    ]
    (pasta / "camara.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in registros),
        encoding="utf-8",
    )
    manifesto = {
        "periodo": ["2025-03-01", "2025-03-31"],
        "cobertura_camara": "completa",
        "texto_senado": False,
        "fontes": {
            "camara": {
                "status": "ok", "registros": 2, "com_texto_integral": 2,
                "com_resumo": 2, "arquivo": "2025/03/camara.jsonl",
            },
        },
    }
    (pasta / "manifesto.json").write_text(
        json.dumps(manifesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    projetos = [
        {"id_registro": "cmsp:projeto:A1", "id_externo": "A1", "casa": "cmsp",
         "ano": 2025, "original": {
             "chave": "A1", "tipo": "PL", "ano": 2025, "data": "2025-02-01",
             "ementa": "Saúde pública", "dataNorma": "2025-02-02",
         }},
    ]
    encerrados = [
        {"id_registro": "cmsp:encerrado:A1", "original": {
            "chave": "A1", "motivo": "PROMULGADO", "data": "2025-05-01",
        }},
    ]
    (pasta / "cmsp_projetos.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in projetos),
        encoding="utf-8")
    (pasta / "cmsp_encerrados.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in encerrados),
        encoding="utf-8")
    return [
        "2025/03/manifesto.json", "2025/03/camara.jsonl",
        "2025/03/cmsp_projetos.jsonl", "2025/03/cmsp_encerrados.jsonl",
    ]


class ReproducaoTest(unittest.TestCase):
    def test_diretorio_vazio_gera_630_nao_estimaveis_e_repete(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            dados = base / "dados"
            dados.mkdir()
            saida = base / "saida"
            executar(dados, saida)
            primeiro = instantaneo(saida)

            grade = pd.read_csv(saida / "TODAS_AS_630_ESPECIFICACOES.csv")
            self.assertEqual(len(grade), 630)
            self.assertEqual(grade.groupby("bloco").size().to_dict(),
                             {"cox": 18, "logit": 36, "temporal": 576})
            self.assertTrue(grade.status.eq("nao_estimavel").all())
            self.assertTrue(grade.motivo.eq("Insumo ausente").all())
            self.assertTrue(grade.coeficiente.isna().all())

            relatorio = (saida / "RELATORIO_INTEGRAL.md").read_text(encoding="utf-8")
            self.assertEqual(relatorio.count("\n### "), 630)
            self.assertIn("Derivação da grade", relatorio)

            resumo = json.loads((saida / "resumo.json").read_text(encoding="utf-8"))
            self.assertEqual(resumo["grade_declarada"]["total"], 630)
            self.assertEqual(resumo["status"], {"estimado": 0, "nao_estimavel": 630})

            executar(dados, saida)
            self.assertEqual(instantaneo(saida), primeiro)

    def test_fixture_lista_sha256_e_repete_byte_a_byte(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            dados = base / "dados"
            esperados = escrever_fixture(dados)
            saida = base / "saida"
            executar(dados, saida)
            primeiro = instantaneo(saida)

            grade = pd.read_csv(saida / "TODAS_AS_630_ESPECIFICACOES.csv")
            self.assertEqual(len(grade), 630)

            manifesto = json.loads(
                (saida / "MANIFESTO_REPRODUCAO.json").read_text(encoding="utf-8"))
            self.assertEqual(manifesto["grade_declarada"]["total"], 630)
            self.assertIn("git_commit", manifesto)
            self.assertIn("python", manifesto)
            self.assertIn("statsmodels", manifesto["pacotes"])
            insumos = {item["arquivo"]: item for item in manifesto["insumos"]}
            for relativo in esperados:
                self.assertIn(relativo, insumos)
                digest = hashlib.sha256((dados / relativo).read_bytes()).hexdigest()
                self.assertEqual(insumos[relativo]["sha256"], digest)

            executar(dados, saida)
            self.assertEqual(instantaneo(saida), primeiro)


if __name__ == "__main__":
    unittest.main()
