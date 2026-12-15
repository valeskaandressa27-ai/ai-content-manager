"""Cálculo da próxima execução de uma regra (no fuso configurado em USAGE_TIMEZONE)."""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


def compute_next_run(
    *, frequency: str, weekday: int | None, run_hour: int, tz: ZoneInfo, after: datetime
) -> datetime:
    """Primeira ocorrência estritamente posterior a `after`, devolvida em UTC."""
    local_after = after.astimezone(tz)
    day = local_after.date()
    for offset in range(0, 9):
        candidate_day = day + timedelta(days=offset)
        if frequency == "weekly" and candidate_day.weekday() != weekday:
            continue
        candidate = datetime.combine(candidate_day, time(hour=run_hour), tzinfo=tz)
        if candidate > local_after:
            return candidate.astimezone(timezone.utc)
    raise ValueError("Não foi possível calcular a próxima execução.")
