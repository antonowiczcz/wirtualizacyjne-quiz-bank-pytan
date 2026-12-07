from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_get_categories():
    res = client.get("/categories")
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_get_questions_ok_and_404():
    res = client.get("/questions/1")
    assert res.status_code == 200
    assert isinstance(res.json(), list)

    res_404 = client.get("/questions/99999")
    assert res_404.status_code == 404


def test_get_random_question_ok_and_404():
    res = client.get("/question/1")
    assert res.status_code == 200
    assert "question" in res.json()

    res_404 = client.get("/question/99999")
    assert res_404.status_code == 404


def test_check_answer_ok_and_404():
    res = client.get("/check/1/Warszawa")
    assert res.status_code == 200
    assert "correct" in res.json()

    res_404 = client.get("/check/99999/test")
    assert res_404.status_code == 404


def test_add_question_errors():
    empty_question_response = client.post("/questions", json={
        "question": "   ",
        "options": ["A", "B"],
        "answer": "A",
        "category_id": 1
    })
    assert empty_question_response.status_code == 400

    too_few_options_response = client.post("/questions", json={
        "question": "Test?",
        "options": ["A"],
        "answer": "A",
        "category_id": 1
    })
    assert too_few_options_response.status_code == 400

    invalid_category_response = client.post("/questions", json={
        "question": "Test?",
        "options": ["A", "B"],
        "answer": "A",
        "category_id": 99999
    })
    assert invalid_category_response.status_code == 404


def test_delete_and_restore_and_archive_and_errors():
    created = client.post("/questions?user=tester", json={
        "question": "Pytanie testowe?",
        "options": ["Tak", "Nie"],
        "answer": "Tak",
        "category_id": 1
    })
    assert created.status_code == 201
    qid = created.json()["id"]

    res_del = client.delete(f"/questions/{qid}?user=tester")
    assert res_del.status_code == 200

    res_del_404 = client.delete("/questions/99999")
    assert res_del_404.status_code == 404

    res_arch = client.get("/archive")
    assert res_arch.status_code == 200
    assert any(q["id"] == qid for q in res_arch.json())

    res_rest = client.post(f"/questions/{qid}/restore?user=tester")
    assert res_rest.status_code == 200

    res_rest_404 = client.post("/questions/99999/restore")
    assert res_rest_404.status_code == 404


def test_get_history_404():
    res_404 = client.get("/questions/99999/history")
    assert res_404.status_code == 404


def test_history_client_change():
    created = client.post("/questions?user=klient", json={
        "question": "Test historii?",
        "options": ["A", "B"],
        "answer": "A",
        "category_id": 1
    })
    assert created.status_code == 201
    qid = created.json()["id"]

    history = client.get(f"/questions/{qid}/history")
    assert history.status_code == 200
    assert history.json()[0]["action"] == "CREATE"
    assert history.json()[0]["changed_by"] == "klient"
