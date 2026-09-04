from pathlib import Path
from urllib.parse import urlencode

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .auth import current_user
from .config import BASE_DIR, UPLOAD_DIR
from .db import get_db, init_db
from .routes import actions, pages

app = FastAPI(title="绘圈 · 图片收藏站", docs_url=None, redoc_url=None)

init_db()

templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))
templates.env.globals["CATEGORIES"] = ["全部", "风景", "星空", "樱花", "城市", "海景", "插画", "其他"]

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "app" / "static")), name="static")
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

app.include_router(pages.router)
app.include_router(actions.router)


def _active_nav(path: str) -> str:
    if path == "/":
        return "gallery"
    if path.startswith("/upload"):
        return "upload"
    if path.startswith("/admin"):
        return "admin"
    if path.startswith("/login"):
        return "login"
    if path.startswith("/image/"):
        return "gallery"
    return ""


def _site_setting(key: str, default: str = "") -> str:
    with get_db() as db:
        row = db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        if not row:
            return default
        value = row["value"]
        if key != "background_image_url" or not value.startswith("/uploads/"):
            return value
        rel = value[len("/uploads/"):]
        img = db.execute(
            "SELECT filename FROM images WHERE filename = ? OR thumb = ? OR medium = ?",
            (rel, rel, rel),
        ).fetchone()
        return f"/uploads/{img['filename']}" if img else value


def render(request: Request, name: str, **kw):
    kw.setdefault("active", _active_nav(request.url.path))
    kw.setdefault("background_image_url", _site_setting("background_image_url", ""))
    return templates.TemplateResponse(
        request, name, {"current_user": current_user(request), **kw}
    )


def redirect_to_login(request: Request, next_url: str | None = None):
    target = next_url or request.url.path
    return RedirectResponse(f"/login?{urlencode({'next': target})}", status_code=303)


# 让路由复用渲染辅助
pages.render = render
pages.redirect_to_login = redirect_to_login
actions.render = render
actions.redirect_to_login = redirect_to_login
