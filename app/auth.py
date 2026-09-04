from datetime import datetime, timedelta

from fastapi import Request

from .config import SESSION_COOKIE, SESSION_DAYS
from .db import get_db
from .security import new_token


def create_session(db, user_id: int) -> str:
    token = new_token()
    expires = (datetime.now() + timedelta(days=SESSION_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    # 顺带清理已过期的会话，避免 sessions 表无限增长
    db.execute("DELETE FROM sessions WHERE expires_at <= datetime('now','localtime')")
    db.execute(
        "INSERT INTO sessions(token, user_id, expires_at) VALUES(?, ?, ?)",
        (token, user_id, expires),
    )
    return token


def current_user(request: Request):
    # 同一请求内缓存，避免页面路由与 render() 重复查询
    if hasattr(request.state, "_pw_user"):
        return request.state._pw_user
    token = request.cookies.get(SESSION_COOKIE)
    user = None
    if token:
        with get_db() as db:
            user = db.execute(
                """SELECT u.* FROM sessions s
                   JOIN users u ON u.id = s.user_id
                   WHERE s.token = ? AND s.expires_at > datetime('now','localtime')""",
                (token,),
            ).fetchone()
    request.state._pw_user = user
    return user


def logout_token(db, request: Request) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        db.execute("DELETE FROM sessions WHERE token = ?", (token,))
