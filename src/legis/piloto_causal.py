"""Diferenças-em-Diferenças descritivas para choque externo e agenda legislativa.

Não estima efeito causal do discurso sobre adoção de políticas. A identificação
do efeito do choque exige tendências paralelas, estabilidade e ausência de
spillovers diferenciais, hipóteses não garantidas por este piloto.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
import re
import unicodedata

UF_TRATADA = "RS"
UFS_CONTROLE = ("BA", "CE", "GO", "MG", "PA", "PE", "PR", "RJ", "SC", "SP")
UFS = (UF_TRATADA,) + UFS_CONTROLE
INICIO = date(2024, 2, 26)
EVENTO = date(2024, 5, 1)
SEMANAS_TRANSICAO = (date(2024, 4, 22), date(2024, 4, 29))
INICIO_POS = date(2024, 5, 6)
FIM = date(2024, 6, 30)
SEMANAS_PRE = tuple(INICIO + timedelta(weeks=k) for k in range(8))
SEMANAS_POS = tuple(INICIO_POS + timedelta(weeks=k) for k in range(8))
SEMANAS = SEMANAS_PRE + SEMANAS_POS

# O dicionário de classificação não contém nomes geográficos.
TERMOS_PROTECAO = (
    "assistencia social", "auxilio emergencial", "bolsa familia",
    "cadastro unico", "desabrigad", "desalojad", "enchent", "inundac",
    "calamidade", "defesa civil", "ajuda humanitaria", "apoio humanitario",
    "abrigo temporario", "reconstruc", "moradia",
)
TERMOS_PLACEBO = (
    "alfabetizac", "ensino superior", "educacao infantil", "universidade",
    "professor", "escola publica", "educacao basica",
)


def sem_acentos(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in texto if not unicodedata.combining(c)).lower()


def classificar(texto: str, termos: tuple[str, ...] = TERMOS_PROTECAO) -> bool:
    alvo = sem_acentos(texto)
    return any(re.search(r"(?<!\w)" + re.escape(t) + r"\w*", alvo) is not None
               for t in termos)


def semana_inicio(iso: str) -> date:
    dia = datetime.fromisoformat(iso.replace("Z", "+00:00")).date()
    return dia - timedelta(days=dia.weekday())


def painel_balanceado(parlamentares: list[dict], discursos: list[dict]) -> list[dict]:
    """Uma observação por parlamentar-semana; ausência de fala = zero.

    Registro sem transcrição continua sendo fala; apenas o texto disponível
    alimenta o dicionário temático. Exclusão da semana de transição evita
    contaminação do corte.
    """
    chaves = {str(p["id"]) for p in parlamentares}
    contagens = defaultdict(lambda: [0, 0, 0, 0])
    id_vistos = set()
    for item in discursos:
        codigo = str(item.get("id_registro"))
        if codigo in id_vistos:
            continue
        id_vistos.add(codigo)
        parlamentar = str(item.get("id_orador"))
        if parlamentar not in chaves or not item.get("data_hora"):
            continue
        semana = semana_inicio(item["data_hora"])
        if semana not in SEMANAS:
            continue
        contagens[(parlamentar, semana)][0] += 1
        palavra = item.get("texto")
        if not palavra:
            continue
        contagens[(parlamentar, semana)][1] += 1
        contagens[(parlamentar, semana)][2] += int(classificar(palavra, TERMOS_PROTECAO))
        contagens[(parlamentar, semana)][3] += int(classificar(palavra, TERMOS_PLACEBO))
    saida = []
    for p in parlamentares:
        ident = str(p["id"])
        for semana in SEMANAS:
            total, com_texto, tematico, placebo = contagens[(ident, semana)]
            saida.append({
                "id_deputado": ident, "nome": p.get("nome", ""), "uf": p["siglaUf"],
                "tratado": int(p["siglaUf"] == UF_TRATADA),
                "semana": semana.isoformat(), "pos": int(semana >= INICIO_POS),
                "discursos": total,
                "discursos_com_texto": com_texto,
                "discursos_tema": tematico,
                "discursos_placebo": placebo,
                "falou_tema": int(tematico > 0),
                "falou_placebo": int(placebo > 0),
            })
    return saida


def _media(linhas: list[dict], campo: str) -> float:
    return sum(int(r[campo]) for r in linhas) / len(linhas) if linhas else float("nan")


def _medias_diD(painel: list[dict], campo: str = "falou_tema", ufs_controle: set[str] | None = None) -> dict:
    controles = ufs_controle if ufs_controle is not None else set(UFS_CONTROLE)
    t_pre = [r for r in painel if r["uf"] == "RS" and r["pos"] == 0]
    t_pos = [r for r in painel if r["uf"] == "RS" and r["pos"] == 1]
    c_pre = [r for r in painel if r["uf"] in controles and r["pos"] == 0]
    c_pos = [r for r in painel if r["uf"] in controles and r["pos"] == 1]
    partes = {"tratado_pre": _media(t_pre, campo), "tratado_pos": _media(t_pos, campo),
              "controle_pre": _media(c_pre, campo), "controle_pos": _media(c_pos, campo)}
    if any(v != v for v in partes.values()):
        raise ValueError("Amostra incompleta: faltam tratados ou controles nos dois períodos")
    partes["did"] = ((partes["tratado_pos"] - partes["tratado_pre"])
                     - (partes["controle_pos"] - partes["controle_pre"]))
    return partes


def analisar_piloto(painel: list[dict]) -> dict:
    if not painel:
        raise ValueError("Painel vazio")
    n_membros = len({r["id_deputado"] for r in painel})
    membros_por_uf = {uf: len({r["id_deputado"] for r in painel if r["uf"] == uf})
                      for uf in UFS}
    if not membros_por_uf["RS"] or not all(membros_por_uf[uf] for uf in UFS_CONTROLE):
        raise ValueError("Pelo menos um estado não foi representado")
    semanas_por_deputado = defaultdict(set)
    for linha in painel:
        semanas_por_deputado[linha["id_deputado"]].add(linha["semana"])
    if sum(len(semanas) for semanas in semanas_por_deputado.values()) != len(painel):
        raise ValueError("Painel com observações duplicadas para o mesmo deputado e semana")
    semanas_esperadas = {s.isoformat() for s in SEMANAS}
    if any(semanas != semanas_esperadas for semanas in semanas_por_deputado.values()):
        raise ValueError("Painel desequilibrado: cada deputado deve ter todas as semanas do piloto")
    total_discursos = sum(r["discursos"] for r in painel)
    discursos_com_texto = sum(r["discursos_com_texto"] for r in painel)
    principal = _medias_diD(painel)
    robustez = {}
    for uf in UFS_CONTROLE:
        robustez[uf] = _medias_diD(painel, ufs_controle=set(UFS_CONTROLE) - {uf})["did"]
    inicio_pre, fim_pre = set(s.isoformat() for s in SEMANAS_PRE[:4]), set(s.isoformat() for s in SEMANAS_PRE[4:])
    t_antigo = _media([r for r in painel if r["uf"] == "RS" and r["semana"] in inicio_pre], "falou_tema")
    c_antigo = _media([r for r in painel if r["uf"] != "RS" and r["semana"] in inicio_pre], "falou_tema")
    t_recente = _media([r for r in painel if r["uf"] == "RS" and r["semana"] in fim_pre], "falou_tema")
    c_recente = _media([r for r in painel if r["uf"] != "RS" and r["semana"] in fim_pre], "falou_tema")
    placebo = _medias_diD(painel, "falou_placebo")
    por_semana = []
    for semana in SEMANAS:
        grp = [r for r in painel if r["semana"] == semana.isoformat()]
        por_semana.append({
            "semana": semana.isoformat(),
            "rs": _media([r for r in grp if r["uf"] == "RS"], "falou_tema"),
            "controle": _media([r for r in grp if r["uf"] != "RS"], "falou_tema"),
            "rs_placebo": _media([r for r in grp if r["uf"] == "RS"], "falou_placebo"),
            "controle_placebo": _media([r for r in grp if r["uf"] != "RS"], "falou_placebo"),
        })
    estado_placebo = {}
    for uf in UFS_CONTROLE:
        # Trocar arbitrariamente o tratado entre estados de controle;
        # não é um teste de randomização válido da atribuição real do desastre.
        comparadores = set(UFS_CONTROLE) - {uf}
        temporario = [
            dict(r, uf="RS" if r["uf"] == uf else r["uf"])
            for r in painel if r["uf"] in set(UFS_CONTROLE)
        ]
        estado_placebo[uf] = _medias_diD(temporario, ufs_controle=comparadores)["did"]
    return {
        "desenho": {
            "choque": "enchentes no Rio Grande do Sul",
            "data_choque": EVENTO.isoformat(),
            "semanas_pre": len(SEMANAS_PRE), "semanas_pos": len(SEMANAS_POS),
            "semanas_excluidas": [s.isoformat() for s in SEMANAS_TRANSICAO],
            "interpretacao": "DiD exploratória; NÃO identifica efeito de discursos sobre políticas públicas",
            "unidade": "deputado-semana; zero quando não há discurso",
            "criterio_textual": "dicionário exploratório, sem validação supervisionada",
        },
        "amostra": {
            "n_parlamentares": n_membros, "membros_por_uf": membros_por_uf,
            "n_deputado_semanas": len(painel),
            "n_discursos": total_discursos,
            "n_discursos_com_texto": discursos_com_texto,
            "n_discursos_tema": sum(r["discursos_tema"] for r in painel),
            "frac_sem_fala": sum(r["discursos"] == 0 for r in painel) / len(painel),
            # Sem registros não há transcrição a faltar; evita divisão por zero.
            "frac_sem_transcricao": (
                (total_discursos - discursos_com_texto) / total_discursos
                if total_discursos else 0.0
            ),
        },
        "principal": principal,
        "pre_tendencia_4x4": (t_recente - c_recente) - (t_antigo - c_antigo),
        "placebo_educacao": placebo,
        "robustez_sem_uf": robustez,
        "placebos_estado": estado_placebo,
        "serie_semanal": por_semana,
    }
