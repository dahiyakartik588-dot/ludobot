"""
SQLite persistence for Ludo game sessions.
Stores each chat's session as a JSON blob, keyed by chat_id.
"""

import sqlite3
import json
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ludo_games.db")


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            chat_id INTEGER PRIMARY KEY,
            data TEXT NOT NULL
        )
    """)
    return conn


def session_to_dict(session):
    """Serialize a GameSession (from bot.py) into a plain dict."""
    d = {
        "chat_id": session.chat_id,
        "host_id": session.host_id,
        "state": session.state,
        "join_order": session.join_order,
        "color_of": {str(k): v for k, v in session.color_of.items()},
        "board_msg_id": session.board_msg_id,
        "game": None,
    }
    if session.game is not None:
        g = session.game
        d["game"] = {
            "turn_order": g.turn_order,
            "current_idx": g.current_idx,
            "last_roll": g.last_roll,
            "consecutive_sixes": g.consecutive_sixes,
            "winner": g.winner,
            "positions": {
                color: [t.pos for t in player.tokens]
                for color, player in g.players.items()
            },
        }
    return d


def dict_to_session(d, GameSessionCls, LudoGameCls):
    """Rebuild a GameSession from a stored dict."""
    session = GameSessionCls(chat_id=d["chat_id"], host_id=d["host_id"])
    session.state = d["state"]
    session.join_order = [tuple(x) for x in d["join_order"]]
    session.color_of = {int(k): v for k, v in d["color_of"].items()}
    session.board_msg_id = d.get("board_msg_id")

    if d["game"] is not None:
        gd = d["game"]
        game = LudoGameCls(gd["turn_order"])
        game.current_idx = gd["current_idx"]
        game.last_roll = gd["last_roll"]
        game.consecutive_sixes = gd["consecutive_sixes"]
        game.winner = gd["winner"]
        for color, positions in gd["positions"].items():
            for tok, pos in zip(game.players[color].tokens, positions):
                tok.pos = pos
        session.game = game

    return session


def save_session(session):
    conn = _connect()
    data = json.dumps(session_to_dict(session))
    conn.execute(
        "INSERT INTO sessions (chat_id, data) VALUES (?, ?) "
        "ON CONFLICT(chat_id) DO UPDATE SET data=excluded.data",
        (session.chat_id, data),
    )
    conn.commit()
    conn.close()


def delete_session(chat_id):
    conn = _connect()
    conn.execute("DELETE FROM sessions WHERE chat_id=?", (chat_id,))
    conn.commit()
    conn.close()


def load_all_sessions(GameSessionCls, LudoGameCls):
    conn = _connect()
    rows = conn.execute("SELECT chat_id, data FROM sessions").fetchall()
    conn.close()
    sessions = {}
    for chat_id, data in rows:
        d = json.loads(data)
        sessions[chat_id] = dict_to_session(d, GameSessionCls, LudoGameCls)
    return sessions
