"""Conversão de datas para o fuso local, sem dependências externas."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    FUSO_LOCAL = ZoneInfo("America/Sao_Paulo")
except ZoneInfoNotFoundError:  # Windows sem tzdata; Brasil sem horário de verão desde 2019
    FUSO_LOCAL = timezone(timedelta(hours=-3))

_FORMATOS_DATA_HORA = ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y")


def _localizar(valor: datetime) -> datetime:
    if valor.tzinfo is None or valor.utcoffset() is None:
        return valor.replace(tzinfo=FUSO_LOCAL)
    return valor.astimezone(FUSO_LOCAL)


def _de_data(valor: date) -> datetime:
    return datetime(valor.year, valor.month, valor.day, tzinfo=FUSO_LOCAL)


def data_hora_local(valor: datetime | date | str | None) -> datetime | None:
    """Data e hora em America/Sao_Paulo; None para valores não reconhecidos.

    Texto sem fuso é horário local, não UTC; converter como UTC deslocaria a
    data para o mês anterior nas primeiras horas do dia.
    """
    if isinstance(valor, datetime):
        return _localizar(valor)
    if isinstance(valor, date):
        return _de_data(valor)
    if not isinstance(valor, str):
        return None
    texto = valor.strip()
    if not texto:
        return None
    if len(texto) == 8 and texto.isdigit():
        try:
            return _de_data(datetime.strptime(texto, "%Y%m%d").date())
        except ValueError:
            return None
    for formato in _FORMATOS_DATA_HORA:
        try:
            return _localizar(datetime.strptime(texto, formato))
        except ValueError:
            continue
    try:
        return _localizar(datetime.fromisoformat(texto.replace("Z", "+00:00")))
    except ValueError:
        return None


def mes_local(valor: datetime | date | str | None) -> date | None:
    """Primeiro dia do mês local, ou None quando a data não é reconhecida."""
    local = data_hora_local(valor)
    if local is None:
        return None
    return local.date().replace(day=1)
