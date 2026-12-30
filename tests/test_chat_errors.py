import pytest

GREETING = "이온님, 안녕하세요!"


@pytest.mark.parametrize(
    "path, logged_in, message, status",
    [
        pytest.param("/chats/4", False, GREETING, 401, id="T01"),
        pytest.param("/chats/999", True, GREETING, 404, id="T02"),
        pytest.param("/chats/4", True, "", 422, id="T03"),
        pytest.param("/chats/4", True, "   ", 422, id="T04"),
        pytest.param("/chats/4/stream", False, GREETING, 401, id="T05"),
        pytest.param("/chats/999/stream", True, GREETING, 404, id="T06"),
        pytest.param("/chats/4/stream", True, "", 422, id="T07"),
        pytest.param("/chats/4/stream", True, "   ", 422, id="T08"),
    ],
)
def test_rejection_before_model(client, fan_a, model, path, logged_in, message, status):
    headers = fan_a.headers.copy() if logged_in else {}
    if path.endswith("/stream"):
        headers["Accept"] = "text/event-stream"

    response = client.post(path, headers=headers, json={"message": message})

    assert response.status_code == status
    assert model.calls == []
    assert response.headers["content-type"].split(";")[0] == "application/json"
    detail = response.json()["detail"]
    if status == 422:
        assert any(error["loc"] == ["body", "message"] for error in detail)
    else:
        assert detail
