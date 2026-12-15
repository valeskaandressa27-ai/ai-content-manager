from fastapi import APIRouter, Depends

from app.dependencies.scheduler import require_scheduler_token
from app.dependencies.services import get_scheduled_generation_service
from app.schemas.generation_rule import SchedulerRunResult
from app.services.generation_rule_service import ScheduledGenerationService

router = APIRouter(prefix="/internal", tags=["Scheduler"], include_in_schema=False)


@router.post(
    "/run-scheduled",
    response_model=SchedulerRunResult,
    dependencies=[Depends(require_scheduler_token)],
    summary="Executa as regras vencidas (chamado pelo GitHub Actions)",
)
def run_scheduled(service: ScheduledGenerationService = Depends(get_scheduled_generation_service)):
    return service.run_due()
