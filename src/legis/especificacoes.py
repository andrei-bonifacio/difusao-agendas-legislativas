"""Fonte única da grade de 630 especificações.

A grade não é escrita à mão. Cada linha nasce de um produto cartesiano
declarado neste módulo e repetido no relatório e no manifesto de reprodução.

Bloco temporal: 12 pares ordenados x 6 eixos x 4 defasagens x 2 modelos = 576.
Os 12 pares vêm das quatro instituições com série própria. Toda origem difere
do destino, então há 4 x 3 = 12 pares ordenados. As quatro instituições são as
séries que o relatório entrega: Câmara dos Deputados, Senado, ALMG e as
proposições da CMSP. Proposições da ALMG continuam sendo uma fonte de cobertura,
não um nó temporal, porque a exportação nunca entregou registros.

Bloco logit: 6 eixos x 3 amostras x 2 controles de tipo = 36.
Bloco Cox: 6 eixos x 3 amostras = 18.

Total declarado: 576 + 36 + 18 = 630.

A nota entregue relata 192 modelos temporais estimáveis e 384 não estimáveis.
192 + 384 = 576. Os 384 não são zeros: são linhas preservadas com status
``nao_estimavel`` e um motivo.
"""
from __future__ import annotations

from legis.analise_multinivel import EIXOS, LAGS, MODELOS

INSTITUICOES = (
    "camara_deputados",
    "senado",
    "almg",
    "cmsp_proposicoes",
)

# Uma relação é o par ordenado (origem, destino). O desfecho é uma propriedade
# do destino, porque a série de destino é que mede atenção ou apresentação.
DESFECHOS = {
    "camara_deputados": "atencao_discursiva",
    "senado": "atencao_discursiva",
    "almg": "atencao_em_resumos_almg",
    "cmsp_proposicoes": "apresentacao_de_projetos",
}

RELACOES_TEMPORAIS = [
    (origem, destino)
    for origem in INSTITUICOES
    for destino in INSTITUICOES
    if origem != destino
]

AMOSTRAS = ("todos", "coorte_2019_2023", "somente_pl")
CONTROLES_TIPO = (True, False)
VARIANTES_LOGIT = [(amostra, controle) for amostra in AMOSTRAS for controle in CONTROLES_TIPO]
VARIANTES_COX = AMOSTRAS


def contagens() -> dict[str, int]:
    """Tamanho de cada bloco e total, sempre derivado das listas acima."""
    temporal = len(RELACOES_TEMPORAIS) * len(EIXOS) * len(LAGS) * len(MODELOS)
    logit = len(EIXOS) * len(VARIANTES_LOGIT)
    cox = len(EIXOS) * len(VARIANTES_COX)
    return {"temporal": temporal, "logit": logit, "cox": cox,
            "total": temporal + logit + cox}


def especificacoes_temporais() -> list[dict]:
    """576 descritores de linha, na ordem origem, destino, eixo, defasagem, modelo."""
    linhas = []
    for origem, destino in RELACOES_TEMPORAIS:
        for eixo in EIXOS:
            for lag in LAGS:
                for modelo in MODELOS:
                    linhas.append({
                        "origem": origem,
                        "destino": destino,
                        "desfecho": DESFECHOS[destino],
                        "eixo": eixo,
                        "defasagem_meses": lag,
                        "modelo": modelo,
                    })
    return linhas


def especificacoes_logit() -> list[dict]:
    """36 descritores de linha, na ordem eixo, amostra, controle de tipo."""
    return [
        {"eixo": eixo, "amostra": amostra, "controle_tipo": controle}
        for eixo in EIXOS
        for amostra, controle in VARIANTES_LOGIT
    ]


def especificacoes_cox() -> list[dict]:
    """18 descritores de linha, na ordem eixo, amostra."""
    return [
        {"eixo": eixo, "amostra": amostra}
        for eixo in EIXOS
        for amostra in VARIANTES_COX
    ]
