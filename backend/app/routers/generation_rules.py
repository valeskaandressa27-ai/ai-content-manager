from fastapi import APIRouter, Depends, Response, status

from app.dependencies.auth import get_current_user
from app.dependencies.services import get_generation_rule_service
from app.models import User
from app.schemas.generation_rule import GenerationRuleCreate, GenerationRuleRead, GenerationRuleUpdate
from app.services.generation_rule_service import GenerationRuleService

router = APIRouter(prefix="/generation-rules", tags=["Scheduled generation"])


@router.get("", response_model=list[GenerationRuleRead], summary="Listar regras de geração agendada")
def list_rules(user: User = Depends(get_current_user), service: GenerationRuleService = Depends(get_generation_rule_service)):
    return service.list(user)


@router.post("", response_model=GenerationRuleRead, status_code=status.HTTP_201_CREATED, summary="Criar regra")
def create_rule(
    payload: GenerationRuleCreate,
    user: User = Depends(get_current_user),
    service: GenerationRuleService = Depends(get_generation_rule_service),
):
    return service.create(user, payload)


@router.get("/{rule_id}", response_model=GenerationRuleRead, summary="Detalhar regra")
def get_rule(rule_id: int, user: User = Depends(get_current_user), service: GenerationRuleService = Depends(get_generation_rule_service)):
    return service.get(user, rule_id)


@router.patch("/{rule_id}", response_model=GenerationRuleRead, summary="Editar, pausar ou reativar regra")
def update_rule(
    rule_id: int,
    payload: GenerationRuleUpdate,
    user: User = Depends(get_current_user),
    service: GenerationRuleService = Depends(get_generation_rule_service),
):
    return service.update(user, rule_id, payload)


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Excluir regra")
def delete_rule(rule_id: int, user: User = Depends(get_current_user), service: GenerationRuleService = Depends(get_generation_rule_service)):
    service.delete(user, rule_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
