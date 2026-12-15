"""CRUD das regras de geração agendada e execução das regras vencidas."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.core.config import Settings
from app.core.errors import AILimitReachedError, AIProviderError, ConflictError, NotFoundError
from app.models import Content, GenerationRule, User
from app.models.enums import ContentStatus
from app.repositories.ai_generation_repository import AIGenerationRepository
from app.repositories.content_repository import ContentRepository
from app.repositories.generation_rule_repository import GenerationRuleRepository
from app.repositories.user_repository import UserRepository
from app.schemas.ai import ContentGenerateRequest
from app.schemas.generation_rule import (
    GenerationRuleCreate,
    GenerationRuleUpdate,
    SchedulerRunResult,
)
from app.services.ai.service import AIService
from app.services.schedule import compute_next_run

logger = logging.getLogger("app.scheduler")

MAX_RULES_PER_USER = 10
MAX_RULES_PER_RUN = 10
NOT_FOUND = "Regra não encontrada."
_PARAM_FIELDS = {
    "product_or_service", "target_audience", "objective", "tone", "length", "additional_info", "use_company_context",
}


class GenerationRuleService:
    def __init__(self, rules: GenerationRuleRepository, settings: Settings) -> None:
        self.rules = rules
        self.tz = ZoneInfo(settings.usage_timezone)

    def _next_run(self, rule: GenerationRule, after: datetime | None = None) -> datetime:
        return compute_next_run(
            frequency=rule.frequency,
            weekday=rule.weekday,
            run_hour=rule.run_hour,
            tz=self.tz,
            after=after or datetime.now(timezone.utc),
        )

    def create(self, user: User, payload: GenerationRuleCreate) -> GenerationRule:
        if self.rules.count_owned(user.id) >= MAX_RULES_PER_USER:
            raise ConflictError(
                f"Limite de {MAX_RULES_PER_USER} regras por usuário atingido.", code="RULE_LIMIT_REACHED"
            )
        params = payload.model_dump(include=_PARAM_FIELDS, mode="json", exclude_none=True)
        rule = GenerationRule(
            user_id=user.id,
            name=payload.name,
            content_type=payload.content_type.value,
            input_data=params,
            frequency=payload.frequency,
            weekday=payload.weekday,
            run_hour=payload.run_hour,
            active=True,
        )
        rule.next_run_at = self._next_run(rule)
        return self.rules.add(rule)

    def list(self, user: User) -> list[GenerationRule]:
        return self.rules.list_owned(user.id)

    def get(self, user: User, rule_id: int) -> GenerationRule:
        rule = self.rules.get_owned(user.id, rule_id)
        if rule is None:
            raise NotFoundError(NOT_FOUND)
        return rule

    def update(self, user: User, rule_id: int, payload: GenerationRuleUpdate) -> GenerationRule:
        rule = self.get(user, rule_id)
        changes = {k: v for k, v in payload.model_dump(exclude_unset=True).items() if v is not None}
        reschedule = False
        for field, value in changes.items():
            if field in ("frequency", "weekday", "run_hour") or (field == "active" and value and not rule.active):
                reschedule = True
            setattr(rule, field, value)
        if rule.frequency == "daily":
            rule.weekday = None
        elif rule.weekday is None:
            raise ConflictError("Informe o dia da semana para regras semanais.", code="WEEKDAY_REQUIRED")
        if reschedule:
            rule.next_run_at = self._next_run(rule)
        return self.rules.save(rule)

    def delete(self, user: User, rule_id: int) -> None:
        self.rules.delete(self.get(user, rule_id))


class ScheduledGenerationService:
    """Executa as regras vencidas. Usa o mesmo limite diário da geração manual."""

    def __init__(
        self,
        rules: GenerationRuleRepository,
        users: UserRepository,
        contents: ContentRepository,
        generations: AIGenerationRepository,
        ai: AIService,
        settings: Settings,
    ) -> None:
        self.rules = rules
        self.users = users
        self.contents = contents
        self.generations = generations
        self.ai = ai
        self.tz = ZoneInfo(settings.usage_timezone)

    def run_due(self, now: datetime | None = None) -> SchedulerRunResult:
        now = now or datetime.now(timezone.utc)
        due = self.rules.due(now, MAX_RULES_PER_RUN)
        created = skipped = failed = 0
        blocked_users: set[int] = set()  # usuários que já estouraram o limite neste ciclo

        for rule in due:
            if rule.user_id in blocked_users:
                skipped += 1
                continue
            user = self.users.get(rule.user_id)
            if user is None:
                continue
            try:
                payload = ContentGenerateRequest(content_type=rule.content_type, **rule.input_data)
                response = self.ai.generate_content(user, payload)
            except AILimitReachedError:
                # Não avança: a regra volta a ser tentada quando o limite renovar.
                blocked_users.add(rule.user_id)
                skipped += 1
                self._record(rule, "limit_reached")
                continue
            except AIProviderError:
                failed += 1
                self._record(rule, "failed")
                continue
            except Exception:  # regra inválida ou erro inesperado não pode travar as demais
                logger.exception("Falha inesperada ao executar a regra %s", rule.id)
                failed += 1
                self._record(rule, "failed")
                continue

            content = self.contents.add(
                Content(
                    user_id=user.id,
                    type=rule.content_type,
                    title=f"{rule.name} — {now.astimezone(self.tz):%d/%m/%Y}"[:200],
                    input_data={**rule.input_data, "content_type": rule.content_type, "scheduled_rule_id": rule.id},
                    generated_content=response.generated_content,
                    status=ContentStatus.pending_approval.value,
                )
            )
            generation = self.generations.get_owned(user.id, response.generation_id)
            if generation is not None:
                generation.content_id = content.id
                self.generations.save(generation)

            rule.last_run_at = now
            rule.last_status = "success"
            rule.next_run_at = compute_next_run(
                frequency=rule.frequency, weekday=rule.weekday, run_hour=rule.run_hour, tz=self.tz, after=now
            )
            self.rules.save(rule)
            created += 1

        return SchedulerRunResult(due=len(due), created=created, skipped_limit=skipped, failed=failed)

    def _record(self, rule: GenerationRule, status: str) -> None:
        rule.last_status = status
        self.rules.save(rule)
