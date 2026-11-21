"""Ponto de entrada único da grade de 630 especificações.

Executa os blocos temporal, logit e Cox, concatena uma linha por
especificação e grava o manifesto de reprodução com sha256 de cada insumo.
Duas execuções sobre os mesmos arquivos geram saídas idênticas: nenhum
carimbo de data de execução entra no CSV, no relatório ou no manifesto.

Com um diretório de dados vazio, as 630 linhas continuam sendo emitidas com
status ``nao_estimavel`` e motivo ``Insumo ausente``. Nenhuma linha é
inventada e nenhum valor é imputado como zero.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
from pathlib import Path
import subprocess
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legis.analise_multinivel import (
    EIXOS, construir_series, executar_matriz, preparar_registros,
)
from legis.analise_publicacao import executar_cox, executar_logit, preparar_projetos
from legis.armazenamento import ler_jsonl
from legis.especificacoes import contagens

BLOCOS = ("temporal", "logit", "cox")

COLUNAS_GRADE = (
    "bloco", "origem", "destino", "desfecho", "eixo", "defasagem_meses",
    "modelo", "amostra", "controle_tipo", "status", "coeficiente",
    "erro_padrao", "p_valor", "ic95_inferior", "ic95_superior",
    "n_observacoes", "q_bh", "r_quadrado", "motivo",
)
COLUNAS_COBERTURA = (
    "mes", "fonte", "status", "registros", "com_texto_integral",
    "com_resumo", "cobertura_camara", "texto_senado",
)
COLUNAS_SERIE = (
    "casa", "mes", "eixo", "total_registros", "registros_eixo",
    "proporcao_eixo", "tipo",
)


def _versao(pacote: str) -> str | None:
    try:
        return importlib.metadata.version(pacote)
    except importlib.metadata.PackageNotFoundError:
        return None


def _commit_git() -> str | None:
    try:
        saida = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT,
            capture_output=True, text=True, check=False,
        )
    except OSError:
        return None
    return saida.stdout.strip() or None if saida.returncode == 0 else None


def _sha256(caminho: Path) -> str:
    resumo = hashlib.sha256()
    with caminho.open("rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1024 * 1024), b""):
            resumo.update(bloco)
    return resumo.hexdigest()


def _arquivos_de_dados(dados: Path) -> list[Path]:
    if not dados.exists():
        return []
    extensoes = {".json", ".jsonl", ".csv", ".parquet"}
    return sorted(
        (caminho for caminho in dados.rglob("*")
         if caminho.is_file() and caminho.suffix.lower() in extensoes),
        key=lambda caminho: caminho.relative_to(dados).as_posix(),
    )


def _carregar_cmsp(dados: Path) -> tuple[list[dict], list[dict]]:
    projetos = []
    encerrados = []
    for caminho in sorted(dados.rglob("cmsp_projetos.jsonl")):
        projetos.extend(ler_jsonl(caminho))
    for caminho in sorted(dados.rglob("cmsp_encerrados.jsonl")):
        encerrados.extend(ler_jsonl(caminho))
    return projetos, encerrados


def _unificar(partes: list[pd.DataFrame]) -> pd.DataFrame:
    if not partes:
        return pd.DataFrame(columns=list(COLUNAS_GRADE))
    grade = pd.concat(partes, ignore_index=True, sort=False)
    return grade.reindex(columns=list(COLUNAS_GRADE))


def _rotulo(registro: dict) -> str:
    bloco = registro["bloco"]
    if bloco == "temporal":
        atraso = registro["defasagem_meses"]
        atraso = (str(int(atraso)) if pd.notna(atraso) and float(atraso).is_integer()
                  else str(atraso))
        return (f"{registro['origem']} para {registro['destino']} | "
                f"eixo {registro['eixo']} | defasagem "
                f"{atraso} mês(es) | {registro['modelo']}")
    controle = ("sim" if bool(registro["controle_tipo"]) else "não"
                if pd.notna(registro["controle_tipo"]) else "não se aplica")
    if bloco == "logit":
        return (f"Logit | eixo {registro['eixo']} | amostra {registro['amostra']} | "
                f"controle de tipo {controle}")
    return f"Cox | eixo {registro['eixo']} | amostra {registro['amostra']}"


def _fmt(valor) -> str:
    return f"{valor:.4f}"


def interpretacao(registro: dict) -> str:
    rotulo = _rotulo(registro)
    if registro["status"] != "estimado":
        return f"{rotulo}. Não estimado: {registro['motivo']}. Nenhum efeito foi inferido."
    coeficiente = registro["coeficiente"]
    direcao = "positiva" if coeficiente > 0 else "negativa" if coeficiente < 0 else "nula"
    if registro["bloco"] == "temporal":
        escala = ("unidade(s) de proporção temática para cada unidade do preditor "
                  "(escala 0 a 1)")
    else:
        escala = ("log-razão de chance do desfecho" if registro["bloco"] == "logit"
                  else "log-razão de risco de promulgação")
    texto = (
        f"{rotulo}. Associação {direcao} de {_fmt(coeficiente)} {escala}, "
        f"erro-padrão {_fmt(registro['erro_padrao'])}, "
        f"IC95% [{_fmt(registro['ic95_inferior'])}; {_fmt(registro['ic95_superior'])}], "
        f"p={registro['p_valor']:.4g}, N={int(registro['n_observacoes'])}. "
    )
    if registro["bloco"] == "temporal" and pd.notna(registro.get("q_bh")):
        texto = texto.replace("p=", f"q(BH)={registro['q_bh']:.4g}, p=")
    contem_zero = registro["ic95_inferior"] <= 0 <= registro["ic95_superior"]
    texto += ("O intervalo contém zero; o resultado não é estatisticamente distinto de zero "
              "ao nível de 5%. " if contem_zero else
              "O intervalo não contém zero; há associação estatística neste modelo, "
              "mas não inferência causal. ")
    texto += ("A interpretação depende de cobertura, comparabilidade, classificação "
              "lexical e fatores omitidos.")
    return texto


def _cabecalho_relatorio(selecionados: list[str]) -> list[str]:
    tamanhos = contagens()
    return [
        "# Relatório integral da grade de especificações: Difusão legislativa",
        "",
        "**Escopo planejado:** 2019 a 2025; saúde, educação, segurança pública, "
        "tributação, políticas sociais e costumes.",
        "",
        "**Regra editorial:** todas as especificações planejadas estão neste relatório, "
        "inclusive p≥0,05, estimativas nulas, testes adversos e casos não identificáveis.",
        "",
        "## Derivação da grade",
        "A grade é derivada, não escrita à mão. Quatro instituições com série própria "
        "(Câmara dos Deputados, Senado, ALMG e proposições da CMSP) formam 4 x 3 = 12 "
        "pares ordenados origem-destino. Proposições da ALMG continuam como fonte de "
        "cobertura, não como nó temporal.",
        "",
        f"- Temporal: 12 pares x 6 eixos x 4 defasagens x 2 modelos = {tamanhos['temporal']}.",
        f"- Logit: 6 eixos x 3 amostras x 2 controles de tipo = {tamanhos['logit']}.",
        f"- Cox: 6 eixos x 3 amostras = {tamanhos['cox']}.",
        f"- Total: {tamanhos['total']} especificações.",
        "",
        "Os totais desta execução, por bloco e por status, estão em `resumo.json`. "
        "A nota histórica entregue relata 192 modelos temporais estimáveis em 576; "
        "esta execução calcula os próprios totais e não repete aquele número.",
        "",
        f"**Blocos executados nesta chamada:** {', '.join(selecionados)}.",
        "",
        "Um resultado não estimável não é uma estimativa igual a zero. Pode refletir "
        "ausência de dados completos, deficiência de transcrições, falta de variação ou "
        "problemas de estimabilidade.",
        "",
        "## Limitações comuns",
        "A classificação temática é heurística, não validada manualmente; não mede "
        "sentimento nem posicionamento. Resumos da ALMG não equivalem a transcrições. "
        "Os modelos são associativos: defasagens temporais não bastam para uma afirmação "
        "causal. A cadeia ALMG-CMSP não é uma transmissão estado-município do mesmo "
        "território. No logit, projeto sem encerramento conta como não promulgado até "
        "2025-12-31; no Cox, o mesmo projeto é censurado nessa data.",
        "",
        "## Resultados e interpretações por especificação (sem exclusões)",
        "",
    ]


def _gravar_vazio(caminho: Path, colunas: tuple[str, ...]) -> None:
    caminho.write_text(",".join(colunas) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dados", type=Path, default=ROOT / "data/multinivel")
    parser.add_argument("--saida", type=Path, default=ROOT / "resultados/multinivel")
    parser.add_argument("--blocos", nargs="+", choices=BLOCOS,
                        default=list(BLOCOS))
    args = parser.parse_args()
    selecionados = [bloco for bloco in BLOCOS if bloco in set(args.blocos)]
    completo = selecionados == list(BLOCOS)
    if not completo:
        # Execução parcial não pode dividir pasta com um CSV completo anterior.
        args.saida = args.saida / ("parcial_" + "_".join(selecionados))
    args.saida.mkdir(parents=True, exist_ok=True)

    regs, cobertura = preparar_registros(args.dados)
    if not cobertura.empty:
        cobertura.reindex(columns=list(COLUNAS_COBERTURA)).to_csv(
            args.saida / "cobertura_fontes.csv", index=False, lineterminator="\n")
    else:
        _gravar_vazio(args.saida / "cobertura_fontes.csv", COLUNAS_COBERTURA)

    serie = construir_series(regs, cobertura)
    if not serie.empty:
        serie.reindex(columns=list(COLUNAS_SERIE)).to_csv(
            args.saida / "atencao_instituicoes_temas.csv", index=False,
            lineterminator="\n")
    else:
        _gravar_vazio(args.saida / "atencao_instituicoes_temas.csv", COLUNAS_SERIE)

    projetos = pd.DataFrame()
    if "logit" in selecionados or "cox" in selecionados:
        registros_projetos, registros_encerrados = _carregar_cmsp(args.dados)
        projetos = preparar_projetos(registros_projetos, registros_encerrados)

    partes = []
    if "temporal" in selecionados:
        partes.append(executar_matriz(serie))
    if "logit" in selecionados:
        partes.append(executar_logit(projetos, EIXOS))
    if "cox" in selecionados:
        partes.append(executar_cox(projetos, EIXOS))

    grade = _unificar(partes)
    tamanhos = contagens()
    esperados = {"temporal": tamanhos["temporal"], "logit": tamanhos["logit"],
                 "cox": tamanhos["cox"]}
    for bloco in selecionados:
        obtido = int(grade.bloco.eq(bloco).sum())
        if obtido != esperados[bloco]:
            raise RuntimeError(
                f"Bloco {bloco}: {obtido} linhas, esperado {esperados[bloco]}")
    if completo and len(grade) != tamanhos["total"]:
        raise RuntimeError(
            f"Grade: {len(grade)} linhas, esperado {tamanhos['total']}")

    if completo:
        arquivo_grade = args.saida / "TODAS_AS_630_ESPECIFICACOES.csv"
    else:
        arquivo_grade = args.saida / (
            "ESPECIFICACOES_PARCIAL_" + "_".join(selecionados) + ".csv")
    grade.to_csv(arquivo_grade, index=False, lineterminator="\n")

    por_bloco = {}
    for bloco in selecionados:
        recorte = grade[grade.bloco == bloco]
        por_bloco[bloco] = {
            "total": int(len(recorte)),
            "estimados": int(recorte.status.eq("estimado").sum()),
            "nao_estimaveis": int(recorte.status.ne("estimado").sum()),
        }
    resumo = {
        "projeto": "Difusão legislativa multinível: políticas públicas",
        "intervalo_alvo": "2019-2025",
        "grade_declarada": tamanhos,
        "blocos_selecionados": selecionados,
        "por_bloco": por_bloco,
        "status": {
            "estimado": int(grade.status.eq("estimado").sum()),
            "nao_estimavel": int(grade.status.ne("estimado").sum()),
        },
        "n_modelos_pre_especificados": int(tamanhos["total"]),
        "n_especificacoes_executadas": int(len(grade)),
        "n_estimados": int(grade.status.eq("estimado").sum()),
        "n_nao_estimaveis": int(grade.status.ne("estimado").sum()),
        "n_linhas_corpus_elegivel": int(len(regs)),
        "cobertura": cobertura.to_dict(orient="records") if not cobertura.empty else [],
        "observacao": ("Dados oficiais; classificadores lexicais exploratórios; "
                       "sem identificação causal estabelecida."),
    }
    (args.saida / "resumo.json").write_text(
        json.dumps(resumo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    insumos = []
    for caminho in _arquivos_de_dados(args.dados):
        insumos.append({
            "arquivo": caminho.relative_to(args.dados).as_posix(),
            "sha256": _sha256(caminho),
            "bytes": caminho.stat().st_size,
        })
    manifesto = {
        "projeto": resumo["projeto"],
        "grade_declarada": tamanhos,
        "blocos_selecionados": selecionados,
        "git_commit": _commit_git(),
        "python": platform.python_version(),
        "pacotes": {
            "pandas": _versao("pandas"),
            "numpy": _versao("numpy"),
            "statsmodels": _versao("statsmodels"),
            "difusao-agendas-legislativas": _versao("difusao-agendas-legislativas"),
        },
        "insumos": insumos,
        "observacao": ("Sem data de execução: duas execuções sobre os mesmos "
                       "insumos geram o mesmo arquivo."),
    }
    (args.saida / "MANIFESTO_REPRODUCAO.json").write_text(
        json.dumps(manifesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    linhas = _cabecalho_relatorio(selecionados)
    for _, registro in grade.iterrows():
        linhas.append("### " + _rotulo(registro.to_dict()))
        linhas.append(interpretacao(registro.to_dict()))
        linhas.append("")
    (args.saida / "RELATORIO_INTEGRAL.md").write_text(
        "\n".join(linhas), encoding="utf-8")

    print(json.dumps({
        "grade": tamanhos,
        "blocos_selecionados": selecionados,
        "por_bloco": por_bloco,
        "linhas": int(len(grade)),
        "n_estimados": resumo["n_estimados"],
        "n_nao_estimaveis": resumo["n_nao_estimaveis"],
        "n_linhas_corpus_elegivel": resumo["n_linhas_corpus_elegivel"],
    }, ensure_ascii=False, sort_keys=True))
    print("Todos os resultados gravados em", args.saida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
