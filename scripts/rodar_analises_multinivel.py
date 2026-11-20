"""Gerar tabela de cobertura e arquivo integral de resultados, SEM filtro por p-valor."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legis.analise_multinivel import (
    EIXOS, ESTUDOS, LAGS, MODELOS,
    preparar_registros, construir_series, executar_matriz,
)


def interpretacao(registro: dict) -> str:
    rotulo = (f"{registro['origem']} para {registro['destino']}, eixo "
              f"{registro['eixo']}, defasagem {registro['defasagem_meses']} mês(es), "
              f"modelo {registro['modelo']}.")
    if registro["status"] != "estimado":
        return f"{rotulo} Não estimado: {registro['motivo']}. Nenhum efeito foi inferido."
    b = registro["coeficiente"]
    return (
        f"{rotulo} Associação {'positiva' if b > 0 else 'negativa' if b < 0 else 'nula'} "
        f"de {b:.4f} unidade(s) de proporção temática para cada unidade do preditor "
        f"(escala 0–1), erro-padrão {registro['erro_padrao']:.4f}, "
        f"IC95% [{registro['ic95_inferior']:.4f}; {registro['ic95_superior']:.4f}], "
        f"p={registro['p_valor']:.4g}, q(BH)={registro['q_bh']:.4g}, "
        f"N={int(registro['n_observacoes'])}. "
        + ("O intervalo contém zero; o resultado não é estatisticamente distinto de zero ao nível de 5%. "
           if registro['ic95_inferior'] <= 0 <= registro['ic95_superior']
           else "O intervalo não contém zero; há associação estatística neste modelo, mas não inferência causal. ")
        + "A interpretação depende de cobertura, comparabilidade, classificação lexical e fatores omitidos."
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dados", type=Path, default=ROOT / "data/multinivel")
    p.add_argument("--saida", type=Path, default=ROOT / "resultados/multinivel")
    args = p.parse_args()
    args.saida.mkdir(parents=True, exist_ok=True)
    regs, cobertura = preparar_registros(args.dados)
    if not cobertura.empty:
        cobertura.to_csv(args.saida / "cobertura_fontes.csv", index=False)
    else:
        (args.saida / "cobertura_fontes.csv").write_text(
            "mes,fonte,status,registros,com_texto_integral,com_resumo,cobertura_camara,texto_senado\n",
            encoding="utf-8"
        )
    serie = construir_series(regs, cobertura)
    if not serie.empty:
        serie.to_csv(args.saida / "atencao_instituicoes_temas.csv", index=False)
    else:
        (args.saida / "atencao_instituicoes_temas.csv").write_text(
            "casa,mes,eixo,total_registros,registros_eixo,proporcao_eixo,tipo\n", encoding="utf-8"
        )
    matriz = executar_matriz(serie)
    assert len(matriz) == len(ESTUDOS) * len(EIXOS) * len(LAGS) * len(MODELOS)
    matriz.to_csv(args.saida / "TODAS_AS_ESTIMATIVAS.csv", index=False)
    resumo = {
        "projeto": "Difusão legislativa multinível: políticas públicas",
        "intervalo_alvo": "2019-2025",
        "n_modelos_pre_especificados": int(len(matriz)),
        "n_estimados": int(matriz.status.eq("estimado").sum()),
        "n_nao_estimaveis": int(matriz.status.ne("estimado").sum()),
        "n_linhas_corpus_elegivel": len(regs),
        "cobertura": cobertura.to_dict(orient="records") if not cobertura.empty else [],
        "observacao": "Dados oficiais; classificadores lexicais exploratórios; sem identificação causal estabelecida.",
    }
    (args.saida / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2),
                                             encoding="utf-8")
    linhas = [
        "# Relatório integral de resultados — Pesquisa de difusão legislativa",
        "",
        "**Escopo planejado:** 2019–2025; saúde, educação, segurança pública, tributação, políticas sociais e costumes.",
        "",
        "**Regra editorial:** absolutamente todas as especificações executadas/planejadas estão neste relatório, inclusive p≥0,05, estimativas nulas, testes adversos e casos não identificáveis.",
        "",
        "## Síntese de cobertura",
        f"Registros elegíveis: {resumo['n_linhas_corpus_elegivel']}; modelos estimados: {resumo['n_estimados']}; não estimáveis: {resumo['n_nao_estimaveis']}.",
        "",
        "Um resultado 'não estimável' não é uma estimativa igual a zero. Pode refletir ausência de dados completos, deficiência de transcrições, falta de variação ou problemas de estimabilidade.",
        "",
        "## Limitações comuns",
        "A classificação temática é heurística, não validada manualmente; não mede sentimento nem posicionamento. Resumos da ALMG não equivalem a transcrições. Os modelos são associativos: defasagens temporais não bastam para uma afirmação causal. A cadeia ALMG–CMSP não é uma transmissão estado–município do mesmo território.",
        "",
        "## Resultados e interpretações por especificação (sem exclusões)",
        "",
    ]
    for _, r in matriz.iterrows():
        linhas.append("### " + r["origem"] + " → " + r["destino"] + " | " + r["eixo"] +
                      " | atraso " + str(r["defasagem_meses"]) + " | " + r["modelo"])
        linhas.append(interpretacao(r.to_dict()))
        linhas.append("")
    (args.saida / "RELATORIO_TODOS_OS_RESULTADOS.md").write_text(
        "\n".join(linhas), encoding="utf-8"
    )
    print(json.dumps({k:resumo[k] for k in
                      ("n_modelos_pre_especificados","n_estimados","n_nao_estimaveis","n_linhas_corpus_elegivel")}))
    print("Todos os resultados gravados em", args.saida)


if __name__ == "__main__":
    main()
