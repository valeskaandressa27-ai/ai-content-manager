from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AIGeneration, Content, GenerationRule
from app.services.schedule import compute_next_run

TOKEN = "t" * 40
URL = "/api/internal/run-scheduled"
TZ = ZoneInfo("America/Sao_Paulo")


def rule_payload(**overrides):
    payload = {
        "name": "Legenda semanal",
        "content_type": "instagram_caption",
        "product_or_service": "Esmalte vegano",
        "frequency": "daily",
        "run_hour": 8,
    }
    payload.update(overrides)
    return payload


def make_due(client, rule_id):
    with Session(client.app.state.engine) as db:
        rule = db.get(GenerationRule, rule_id)
        rule.next_run_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()


def run(client, token=TOKEN):
    headers = {"X-Scheduler-Token": token} if token else {}
    return client.post(URL, headers=headers)


# ---- cálculo de agenda -------------------------------------------------------------------------
def test_next_run_daily_today_or_tomorrow():
    after = datetime(2026, 12, 15, 10, 0, tzinfo=TZ)  # 10h local
    nxt = compute_next_run(frequency="daily", weekday=None, run_hour=8, tz=TZ, after=after).astimezone(TZ)
    assert (nxt.day, nxt.hour) == (16, 8)  # 8h de hoje já passou
    nxt = compute_next_run(frequency="daily", weekday=None, run_hour=18, tz=TZ, after=after).astimezone(TZ)
    assert (nxt.day, nxt.hour) == (15, 18)


def test_next_run_weekly_picks_the_right_weekday():
    after = datetime(2026, 12, 15, 10, 0, tzinfo=TZ)  # terça-feira (weekday 1)
    nxt = compute_next_run(frequency="weekly", weekday=0, run_hour=9, tz=TZ, after=after).astimezone(TZ)
    assert nxt.weekday() == 0 and nxt.day == 21  # próxima segunda
    same = compute_next_run(frequency="weekly", weekday=1, run_hour=9, tz=TZ, after=after).astimezone(TZ)
    assert same.day == 22  # terça às 9h já passou -> semana seguinte


# ---- CRUD ---------------------------------------------------------------------------------------
def test_create_list_update_delete_rule(client, user_a):
    created = client.post("/api/generation-rules", headers=user_a, json=rule_payload())
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["active"] is True and body["frequency"] == "daily" and body["weekday"] is None
    assert body["input_data"]["product_or_service"] == "Esmalte vegano"
    assert len(client.get("/api/generation-rules", headers=user_a).json()) == 1

    paused = client.patch(f"/api/generation-rules/{body['id']}", headers=user_a, json={"active": False})
    assert paused.json()["active"] is False
    assert client.delete(f"/api/generation-rules/{body['id']}", headers=user_a).status_code == 204
    assert client.get("/api/generation-rules", headers=user_a).json() == []


def test_weekly_rule_requires_weekday(client, user_a):
    response = client.post("/api/generation-rules", headers=user_a, json=rule_payload(frequency="weekly"))
    assert response.status_code == 422
    ok = client.post("/api/generation-rules", headers=user_a, json=rule_payload(frequency="weekly", weekday=2))
    assert ok.status_code == 201


def test_rule_limit_per_user(client, user_a):
    for _ in range(10):
        assert client.post("/api/generation-rules", headers=user_a, json=rule_payload()).status_code == 201
    response = client.post("/api/generation-rules", headers=user_a, json=rule_payload())
    assert response.status_code == 409 and response.json()["code"] == "RULE_LIMIT_REACHED"


def test_rules_are_private_and_need_auth(client, user_a, user_b):
    rule = client.post("/api/generation-rules", headers=user_a, json=rule_payload()).json()
    assert client.get(f"/api/generation-rules/{rule['id']}", headers=user_b).status_code == 404
    assert client.patch(f"/api/generation-rules/{rule['id']}", headers=user_b, json={"active": False}).status_code == 404
    assert client.delete(f"/api/generation-rules/{rule['id']}", headers=user_b).status_code == 404
    assert client.get("/api/generation-rules").status_code == 401


# ---- endpoint protegido ------------------------------------------------------------------------
def test_endpoint_disabled_without_token_configured(client):
    assert run(client).status_code == 503


def test_endpoint_rejects_missing_or_wrong_token(client_factory):
    client = client_factory(scheduler_token=TOKEN)
    assert run(client, token=None).status_code == 401
    assert run(client, token="x" * 40).status_code == 401
    assert run(client).status_code == 200


def test_short_token_keeps_endpoint_disabled(client_factory):
    client = client_factory(scheduler_token="curto")
    assert run(client, token="curto").status_code == 503


# ---- execução ----------------------------------------------------------------------------------
def test_run_creates_pending_approval_content_and_reschedules(client_factory, fake_ai_factory=None):
    client = client_factory(scheduler_token=TOKEN)
    headers = _auth(client)
    rule = client.post("/api/generation-rules", headers=headers, json=rule_payload()).json()
    assert run(client).json() == {"due": 0, "created": 0, "skipped_limit": 0, "failed": 0}  # ainda não venceu

    make_due(client, rule["id"])
    result = run(client).json()
    assert result == {"due": 1, "created": 1, "skipped_limit": 0, "failed": 0}

    contents = client.get("/api/contents", headers=headers).json()
    assert contents["total"] == 1
    item = contents["items"][0]
    assert item["status"] == "pending_approval"
    assert item["generated_content"] == "Texto gerado pela IA de teste."
    assert item["title"].startswith("Legenda semanal")

    after = client.get(f"/api/generation-rules/{rule['id']}", headers=headers).json()
    assert after["last_status"] == "success"
    assert datetime.fromisoformat(after["next_run_at"]).replace(tzinfo=timezone.utc) > datetime.now(timezone.utc)
    assert run(client).json()["due"] == 0  # não gera de novo

    with Session(client.app.state.engine) as db:
        generation = db.scalar(select(AIGeneration))
        assert generation.status == "success" and generation.content_id is not None


def test_paused_rule_is_not_executed(client_factory):
    client = client_factory(scheduler_token=TOKEN)
    headers = _auth(client)
    rule = client.post("/api/generation-rules", headers=headers, json=rule_payload()).json()
    client.patch(f"/api/generation-rules/{rule['id']}", headers=headers, json={"active": False})
    make_due(client, rule["id"])
    assert run(client).json()["due"] == 0


def test_daily_limit_is_respected_and_rule_is_retried_later(client_factory):
    client = client_factory(scheduler_token=TOKEN, ai_daily_generation_limit=1)
    headers = _auth(client)
    first = client.post("/api/generation-rules", headers=headers, json=rule_payload(name="Regra A")).json()
    second = client.post("/api/generation-rules", headers=headers, json=rule_payload(name="Regra B")).json()
    make_due(client, first["id"])
    make_due(client, second["id"])

    result = run(client).json()
    assert result["created"] == 1 and result["skipped_limit"] == 1
    assert len(client.app.state.fake_provider.calls) == 1  # a 2ª nem chamou a IA

    pending = client.get(f"/api/generation-rules/{second['id']}", headers=headers).json()
    assert pending["last_status"] == "limit_reached"
    assert datetime.fromisoformat(pending["next_run_at"]).replace(tzinfo=timezone.utc) < datetime.now(timezone.utc)


def test_provider_failure_does_not_lose_rule_or_consume_limit(client_factory):
    from app.core.errors import AIProviderError

    client = client_factory(scheduler_token=TOKEN, ai_daily_generation_limit=1)
    headers = _auth(client)
    rule = client.post("/api/generation-rules", headers=headers, json=rule_payload()).json()
    make_due(client, rule["id"])
    client.app.state.fake_provider.error = AIProviderError()

    assert run(client).json() == {"due": 1, "created": 0, "skipped_limit": 0, "failed": 1}
    assert client.get("/api/contents", headers=headers).json()["total"] == 0

    client.app.state.fake_provider.error = None  # IA volta: a mesma regra roda no próximo ciclo
    assert run(client).json()["created"] == 1
    with Session(client.app.state.engine) as db:
        assert db.scalars(select(Content)).all()


def _auth(client):
    from tests.helpers import auth_headers

    return auth_headers(client, "ana@example.com", "Ana")
