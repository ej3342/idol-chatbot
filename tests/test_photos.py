def test_E01_failed_photo_restores_quota_for_retry(client, db, fan_a, photo):
    day = "2027-01-01"
    with db() as connection:
        connection.execute("INSERT INTO photo_usage (user_number, day, used) VALUES (?, ?, 2)", (fan_a.number, day))

    def used_today():
        with db() as connection:
            return connection.execute(
                "SELECT used FROM photo_usage WHERE user_number = ? AND day = ?", (fan_a.number, day)
            ).fetchone()[0]

    photo.side_effect = [None, "/photos/test-photo.png"]
    body = {"message": "방송실 사진 한 장 부탁해요."}
    first = client.post("/chats/4", headers=fan_a.headers, json=body)
    assert first.status_code == 200
    assert first.json() == {"reply": "지금은 사진을 만들지 못했어요. 잠시 뒤에 다시 부탁해 주세요.", "photo_url": None}
    assert photo.call_count == 1
    assert used_today() == 2

    retry = client.post("/chats/4", headers=fan_a.headers, json=body)
    assert retry.status_code == 200
    assert retry.json() == {
        "reply": "부탁하신 순간을 사진 한 장에 담아 봤어요.",
        "photo_url": "/photos/test-photo.png",
    }
    assert photo.call_count == 2
    assert used_today() == 3
