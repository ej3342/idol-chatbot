import json

import pytest

GREETING = "이온님, 안녕하세요!"
GREETING_REPLY = "피유님, 어서 오세요. 오늘 밤도 주파수가 잘 맞네요."
PHOTO_REQUEST = "방송실 사진 한 장 부탁해요."
PHOTO_STATUS = "잠시만 기다려 주세요. 지금의 순간을 사진에 담고 있어요."
PHOTO_REPLY = "부탁하신 순간을 사진 한 장에 담아 봤어요."
PHOTO_URL = "/photos/test-photo.png"

OLD_A = {"message": "피유의 첫 사연", "reply": "반가워요, 피유님.", "photo_url": None}
OLD_B = {"message": "별이의 첫 사연", "reply": "반가워요, 별이님.", "photo_url": None}


@pytest.fixture
def history(db, fan_a, fan_b):
    with db() as connection:
        for fan, record in [(fan_a, OLD_A), (fan_b, OLD_B)]:
            connection.execute(
                """INSERT INTO chats (user_number, idol_number, message, reply, created_at)
                   VALUES (?, 4, ?, ?, '2027-01-01T11:00:00+09:00')""",
                (fan.number, record["message"], record["reply"]),
            )


def assert_saved(client, db, fan_a, fan_b, message, reply, photo_url):
    with db() as connection:
        rows = connection.execute(
            "SELECT user_number, idol_number, message, reply, photo_url FROM chats ORDER BY chat_number"
        ).fetchall()
    assert rows == [
        (fan_a.number, 4, OLD_A["message"], OLD_A["reply"], None),
        (fan_b.number, 4, OLD_B["message"], OLD_B["reply"], None),
        (fan_a.number, 4, message, reply, photo_url),
    ]

    new_record = {"message": message, "reply": reply, "photo_url": photo_url}
    for fan, expected in [(fan_a, [OLD_A, new_record]), (fan_b, [OLD_B])]:
        response = client.get("/chats/4", headers=fan.headers)
        assert response.status_code == 200
        assert response.json() == expected


def read_events(client, fan, message):
    response = client.post(
        "/chats/4/stream",
        headers={**fan.headers, "Accept": "text/event-stream"},
        json={"message": message},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].split(";")[0] == "text/event-stream"

    # done 뒤의 중복 이벤트도 검사할 수 있도록 응답 전체를 읽는다.
    events = []
    for block in response.text.replace("\r\n", "\n").split("\n\n"):
        fields = dict(line.split(":", 1) for line in block.splitlines() if not line.startswith(":"))
        if fields:
            events.append((fields["event"].strip(), json.loads(fields["data"])))
    return events


def assert_tokens_and_done(events, reply, photo_url):
    assert len(events) >= 2
    assert events[-1] == ("done", {"photo_url": photo_url})
    tokens = events[:-1]
    assert all(name == "token" and data["text"] for name, data in tokens)
    assert "".join(data["text"] for _, data in tokens) == reply


@pytest.mark.usefixtures("history")
def test_T09_normal_chat(client, db, fan_a, fan_b, model):
    response = client.post("/chats/4", headers=fan_a.headers, json={"message": GREETING})

    assert response.status_code == 200
    assert GREETING in model.calls
    assert response.json() == {"reply": GREETING_REPLY, "photo_url": None}
    assert_saved(client, db, fan_a, fan_b, GREETING, GREETING_REPLY, None)


@pytest.mark.usefixtures("history")
def test_T10_stream_greeting(client, db, fan_a, fan_b, model):
    events = read_events(client, fan_a, GREETING)

    assert GREETING in model.calls
    assert_tokens_and_done(events, GREETING_REPLY, None)
    assert_saved(client, db, fan_a, fan_b, GREETING, GREETING_REPLY, None)


@pytest.mark.usefixtures("history")
def test_T11_stream_photo(client, db, fan_a, fan_b, photo):
    events = read_events(client, fan_a, PHOTO_REQUEST)

    photo.assert_called_once()
    assert events[0] == ("status", {"message": PHOTO_STATUS})
    assert_tokens_and_done(events[1:], PHOTO_REPLY, PHOTO_URL)
    assert_saved(client, db, fan_a, fan_b, PHOTO_REQUEST, PHOTO_REPLY, PHOTO_URL)
