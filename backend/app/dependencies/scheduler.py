import logging
import secrets

from fastapi import Depends, Header

from app.core.config import Settings
from app.core.errors import AppError, UnauthorizedError
from app.dependencies.settings import get_app_settings

logger = logging.getLogger("app.scheduler")
MIN_TOKEN_LENGTH = 32


class SchedulerDisabledError(AppError):
    status_code = 503
    code = "SCHEDULER_DISABLED"
    message = "O agendador não está configurado."


def require_scheduler_token(
    x_scheduler_token: str | None = Header(default=None),
    settings: Settings = Depends(get_app_settings),
) -> None:
    expected = settings.scheduler_token
    if len(expected) < MIN_TOKEN_LENGTH:
        raise SchedulerDisabledError()
    if not x_scheduler_token or not secrets.compare_digest(x_scheduler_token.encode(), expected.encode()):
        logger.warning("Tentativa de acionar o agendador com token inválido")
        raise UnauthorizedError("Token do agendador inválido.", code="SCHEDULER_TOKEN_INVALID")
