from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import GenerationRule


class GenerationRuleRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_owned(self, user_id: int, rule_id: int) -> GenerationRule | None:
        return self.db.scalar(
            select(GenerationRule).where(GenerationRule.id == rule_id, GenerationRule.user_id == user_id)
        )

    def list_owned(self, user_id: int) -> list[GenerationRule]:
        return list(
            self.db.scalars(
                select(GenerationRule).where(GenerationRule.user_id == user_id).order_by(GenerationRule.id)
            ).all()
        )

    def count_owned(self, user_id: int) -> int:
        return self.db.scalar(select(func.count()).select_from(GenerationRule).where(GenerationRule.user_id == user_id)) or 0

    def due(self, now: datetime, limit: int) -> list[GenerationRule]:
        return list(
            self.db.scalars(
                select(GenerationRule)
                .where(GenerationRule.active.is_(True), GenerationRule.next_run_at <= now)
                .order_by(GenerationRule.next_run_at, GenerationRule.id)
                .limit(limit)
            ).all()
        )

    def add(self, rule: GenerationRule) -> GenerationRule:
        self.db.add(rule)
        self.db.commit()
        return rule

    def save(self, rule: GenerationRule) -> GenerationRule:
        self.db.commit()
        return rule

    def delete(self, rule: GenerationRule) -> None:
        self.db.delete(rule)
        self.db.commit()
