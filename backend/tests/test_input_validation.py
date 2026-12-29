
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_message_over_2000_characters_is_rejected():
    response = client.post(
        "/chat",
        json={"message": "a" * 2001}
    )

    assert response.status_code == 422


def test_message_with_2000_characters_is_accepted_by_validation(
    monkeypatch
):
    from app import main

    monkeypatch.setattr(
        main,
        "generate_response",
        lambda message: "Test response"
    )

    response = client.post(
        "/chat",
        json={"message": "a" * 2000}
    )

    assert response.status_code == 200


def test_missing_message_is_rejected():
    response = client.post(
        "/chat",
        json={}
    )

    assert response.status_code == 422
