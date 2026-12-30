import json
import sqlite3
from typing import Any

from app.db import idols


def _with_image_url(row: sqlite3.Row) -> dict[str, Any]:
    idol = dict(row)
    idol["image_url"] = f"/profiles/{idol.pop('image')}"
    return idol


def list_idols(connection: sqlite3.Connection) -> list[dict[str, Any]]:
    return [_with_image_url(row) for row in idols.list_idols(connection)]


def find_idol(connection: sqlite3.Connection, idol_number: int) -> dict[str, Any] | None:
    row = idols.find_idol(connection, idol_number)
    if row is None:
        return None
    profile = _with_image_url(row)
    profile["likes"] = json.loads(profile["likes"])
    return profile
