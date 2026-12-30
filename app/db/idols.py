import sqlite3


def list_idols(connection: sqlite3.Connection) -> list[sqlite3.Row]:
    return connection.execute("SELECT idol_number, name, image FROM idols ORDER BY idol_number").fetchall()


def find_idol(connection: sqlite3.Connection, idol_number: int) -> sqlite3.Row | None:
    return connection.execute("SELECT * FROM idols WHERE idol_number = ?", (idol_number,)).fetchone()
