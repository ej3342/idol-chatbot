def test_E02_only_owner_can_delete_memo(client, db, fan_a, fan_b):
    content = "저는 손편지를 좋아해요."
    with db() as connection:
        memo_id = connection.execute(
            "INSERT INTO memos (user_number, idol_number, content) VALUES (?, 4, ?)", (fan_a.number, content)
        ).lastrowid

    def stored_memo():
        with db() as connection:
            return connection.execute(
                "SELECT user_number, idol_number, content FROM memos WHERE memo_number = ?", (memo_id,)
            ).fetchone()

    def owner_memos():
        response = client.get("/memos", headers=fan_a.headers)
        assert response.status_code == 200
        return response.json()

    path = f"/memos/{memo_id}"
    denied = client.delete(path, headers=fan_b.headers)
    assert denied.status_code == 403
    assert stored_memo() == (fan_a.number, 4, content)
    assert owner_memos() == [{"memo_number": memo_id, "idol_number": 4, "content": content}]

    deleted = client.delete(path, headers=fan_a.headers)
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert stored_memo() is None
    assert owner_memos() == []
