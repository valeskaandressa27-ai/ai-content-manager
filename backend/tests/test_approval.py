from tests.helpers import content_payload


def create(client, headers, **overrides):
    response = client.post("/api/contents", headers=headers, json=content_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def act(client, headers, content_id, action):
    return client.post(f"/api/contents/{content_id}/{action}", headers=headers)


def test_full_approval_flow(client, user_a):
    content = create(client, user_a)
    assert act(client, user_a, content["id"], "submit").json()["status"] == "pending_approval"
    assert act(client, user_a, content["id"], "approve").json()["status"] == "approved"


def test_reject_then_resubmit(client, user_a):
    content = create(client, user_a, status="draft")
    act(client, user_a, content["id"], "submit")
    assert act(client, user_a, content["id"], "reject").json()["status"] == "rejected"
    assert act(client, user_a, content["id"], "submit").json()["status"] == "pending_approval"


def test_cannot_approve_without_submitting(client, user_a):
    content = create(client, user_a)
    response = act(client, user_a, content["id"], "approve")
    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_STATUS_TRANSITION"


def test_cannot_submit_twice_or_resubmit_approved(client, user_a):
    content = create(client, user_a)
    act(client, user_a, content["id"], "submit")
    assert act(client, user_a, content["id"], "submit").status_code == 409
    act(client, user_a, content["id"], "approve")
    assert act(client, user_a, content["id"], "submit").status_code == 409


def test_workflow_status_cannot_be_set_directly(client, user_a):
    assert client.post("/api/contents", headers=user_a, json=content_payload(status="approved")).status_code == 422
    content = create(client, user_a)
    response = client.patch(f"/api/contents/{content['id']}", headers=user_a, json={"status": "approved"})
    assert response.status_code == 422


def test_other_user_cannot_change_approval(client, user_a, user_b):
    content = create(client, user_a)
    assert act(client, user_b, content["id"], "submit").status_code == 404


def test_requires_auth_and_filter_by_status(client, user_a):
    content = create(client, user_a)
    assert client.post(f"/api/contents/{content['id']}/submit").status_code == 401
    act(client, user_a, content["id"], "submit")
    listed = client.get("/api/contents?status=pending_approval", headers=user_a).json()
    assert listed["total"] == 1
