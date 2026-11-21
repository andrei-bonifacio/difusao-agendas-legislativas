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


TEMAS = ("saúde pública e vacina", "educação e escola", "segurança pública e polícia")


def _meses(inicio: tuple[int, int] = (2019, 1),
           fim: tuple[int, int] = (2021, 6)) -> list[tuple[int, int]]:
    meses = []
    ano, mes = inicio
    while (ano, mes) <= fim:
        meses.append((ano, mes))
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    return meses


def escrever_fixture_estimavel(dados: Path) -> None:
    """Trinta meses com as quatro séries e projetos suficientes para estimar."""
    for indice, (ano, mes) in enumerate(_meses()):
        pasta = dados / str(ano) / f"{mes:02d}"
        pasta.mkdir(parents=True)
        arquivos = {}
        for casa, campo in (("camara", "texto"), ("senado", "texto"), ("almg", "resumo")):
            registros = []
            for eixo_indice in range(3):
                # Contagem com período 5, que não divide 12: evita que a
                # proporção seja função exata do mês e deixe o desenho
                # sazonal com posto deficiente.
                for repeticao in range(1 + (indice * (eixo_indice + 2) + eixo_indice) % 5):
                    registros.append({
                        "id_registro": f"{casa}:{ano}{mes:02d}:{eixo_indice}:{repeticao}",
                        "casa": "camara_deputados" if casa == "camara" else casa,
                        "fonte": casa,
                        "data_hora": (f"{ano}-{mes:02d}-"
                                      f"{1 + (repeticao * 3 + eixo_indice) % 27:02d}T10:00:00"),
                        "tipo_registro": "pronunciamento",
                        "id_externo": f"{eixo_indice}-{repeticao}",
                        campo: TEMAS[eixo_indice],
                    })
            arquivos[casa] = registros

        projetos, encerrados = [], []
        for posicao in range(4):
            chave = f"P{ano}{mes:02d}{posicao}"
            tema_indice = (posicao + indice) % 3
            promulgado = posicao == 0 or (indice + posicao) % 5 == 0
            projetos.append({
                "id_registro": f"cmsp:projeto:{chave}", "id_externo": chave,
                "casa": "cmsp", "ano": ano, "resumo": TEMAS[tema_indice],
                "original": {
                    "chave": chave, "tipo": "PL" if posicao % 2 == 0 else "PDL",
                    "ano": ano, "data": f"{ano}-{mes:02d}-10",
                    "ementa": TEMAS[tema_indice],
                    "dataNorma": f"{ano}-{mes:02d}-11",
                },
            })
            if promulgado:
                encerrados.append({
                    "id_registro": f"cmsp:encerrado:{chave}",
                    "original": {"chave": chave, "motivo": "PROMULGADO",
                                 "data": f"{ano + (mes == 12)}-{mes % 12 + 1:02d}-05"},
                })

        for nome, registros in arquivos.items():
            (pasta / f"{nome}.jsonl").write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in registros),
                encoding="utf-8",
            )
        (pasta / "cmsp_projetos.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in projetos),
            encoding="utf-8",
        )
        (pasta / "cmsp_encerrados.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in encerrados),
            encoding="utf-8",
        )
        manifesto = {
            "periodo": [f"{ano}-{mes:02d}-01", f"{ano}-{mes:02d}-28"],
            "cobertura_camara": "completa",
            "texto_senado": True,
            "fontes": {
                **{nome: {
                    "status": "ok", "registros": len(registros),
                    "com_texto_integral": len(registros),
                    "com_resumo": len(registros),
                    "arquivo": f"{ano}/{mes:02d}/{nome}.jsonl",
                } for nome, registros in arquivos.items()},
                "cmsp_projetos": {
                    "status": "ok", "registros": len(projetos),
                    "com_texto_integral": 0, "com_resumo": len(projetos),
                    "arquivo": f"{ano}/{mes:02d}/cmsp_projetos.jsonl",
                },
                "cmsp_encerrados": {
                    "status": "ok", "registros": len(encerrados),
                    "com_texto_integral": 0, "com_resumo": 0,
                    "arquivo": f"{ano}/{mes:02d}/cmsp_encerrados.jsonl",
                },
            },
        }
        (pasta / "manifesto.json").write_text(
            json.dumps(manifesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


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

    def test_fixture_com_dados_estima_nos_tres_blocos(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            dados = base / "dados"
            escrever_fixture_estimavel(dados)
            saida = base / "saida"
            executar(dados, saida)

            grade = pd.read_csv(saida / "TODAS_AS_630_ESPECIFICACOES.csv")
            self.assertEqual(len(grade), 630)
            estimados = grade.groupby("bloco").status.apply(
                lambda serie: int(serie.eq("estimado").sum()))
            self.assertGreater(estimados["temporal"], 0)
            self.assertGreater(estimados["logit"], 0)
            self.assertGreater(estimados["cox"], 0)
            self.assertFalse(
                grade.motivo.fillna("").str.contains("Erro de estimação").any(),
                grade[grade.motivo.fillna("").str.contains("Erro de estimação")]
                [["bloco", "eixo", "motivo"]].to_string(),
            )

            resumo = json.loads((saida / "resumo.json").read_text(encoding="utf-8"))
            self.assertGreater(resumo["n_estimados"], 0)
            self.assertEqual(resumo["status"]["estimado"] + resumo["status"]["nao_estimavel"], 630)

    def test_execucao_parcial_nao_sobrescreve_arquivo_completo(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            dados = base / "dados"
            dados.mkdir()
            saida = base / "saida"
            executar(dados, saida)
            completo = (saida / "TODAS_AS_630_ESPECIFICACOES.csv").read_bytes()

            parcial = subprocess.run(
                [sys.executable, str(SCRIPT), "--dados", str(dados),
                 "--saida", str(saida), "--blocos", "logit"],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(parcial.returncode, 0, parcial.stderr)
            self.assertEqual(
                (saida / "TODAS_AS_630_ESPECIFICACOES.csv").read_bytes(), completo)
            self.assertTrue(
                (saida / "parcial_logit" / "ESPECIFICACOES_PARCIAL_logit.csv").exists())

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
