import os
import re
import uuid
from datetime import datetime

from fastapi import APIRouter, Form, Request, UploadFile, File
from fastapi.responses import RedirectResponse
from PIL import Image

from ..auth import create_session, current_user, logout_token
from ..config import (
    ALLOWED_EXT,
    MAX_UPLOAD_MB,
    SESSION_COOKIE,
    SESSION_DAYS,
    THUMB_MAX_SIDE,
    UPLOAD_DIR,
)
from ..db import get_db
from ..security import hash_password, verify_password

router = APIRouter()

render = None
redirect_to_login = None

USERNAME_RE = re.compile(r"^[\w\u4e00-\u9fff]{2,20}$")


def _safe_next(next_url: str) -> str:
    if not next_url or not next_url.startswith("/") or next_url.startswith("//"):
        return "/"
    return next_url


def _clean_background_image_url(url: str) -> str:
    url = (url or "").strip()[:500]
    if not url:
        return ""
    if any(ch in url for ch in ('"', "'", "(", ")", "<", ">", "\\")):
        return ""
    if url.startswith("/") or url.startswith("http://") or url.startswith("https://"):
        return url
    return ""


def _background_from_uploaded_choice(db, choice: str) -> str:
    choice = (choice or "").strip()
    if not choice:
        return ""
    if not choice.startswith("/uploads/"):
        return ""
    rel = choice[len("/uploads/"):]
    row = db.execute(
        "SELECT filename FROM images WHERE filename = ? OR thumb = ? OR medium = ?",
        (rel, rel, rel),
    ).fetchone()
    return f"/uploads/{row['filename']}" if row else ""


@router.post("/register")
def register(
    request: Request,
    username: str = Form(""),
    password: str = Form(""),
    password2: str = Form(""),
    next: str = Form("/"),
):
    error = ""
    username = username.strip()
    if not USERNAME_RE.match(username):
        error = "用户名需为 2-20 位中文、字母或数字"
    elif len(password) < 6:
        error = "密码至少 6 位"
    elif password != password2:
        error = "两次输入的密码不一致"
    else:
        with get_db() as db:
            exists = db.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone()
            if exists:
                error = "该用户名已被注册"
            else:
                count = db.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
                role = "admin" if count == 0 else "member"
                cur = db.execute(
                    "INSERT INTO users(username, password_hash, role) VALUES(?, ?, ?)",
                    (username, hash_password(password), role),
                )
                token = create_session(db, cur.lastrowid)
                resp = RedirectResponse(_safe_next(next), status_code=303)
                resp.set_cookie(
                    SESSION_COOKIE, token,
                    max_age=SESSION_DAYS * 86400, httponly=True, samesite="lax",
                )
                return resp
    return render(request, "login.html", next=_safe_next(next), error=error, register=True)


@router.post("/login")
def login(
    request: Request,
    username: str = Form(""),
    password: str = Form(""),
    next: str = Form("/"),
):
    with get_db() as db:
        user = db.execute("SELECT * FROM users WHERE username = ?", (username.strip(),)).fetchone()
        if user and verify_password(password, user["password_hash"]):
            token = create_session(db, user["id"])
            resp = RedirectResponse(_safe_next(next), status_code=303)
            resp.set_cookie(
                SESSION_COOKIE, token,
                max_age=SESSION_DAYS * 86400, httponly=True, samesite="lax",
            )
            return resp
    return render(request, "login.html", next=next, error="用户名或密码错误", register=False)


@router.post("/upload")
async def upload(
    request: Request,
    title: str = Form(""),
    description: str = Form(""),
    category: str = Form("其他"),
    file: UploadFile = File(...),
):
    user = current_user(request)
    if not user:
        return redirect_to_login(request, "/upload")
    title = title.strip()[:60]
    if not title:
        title = "未命名"
    category = category or "其他"
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXT:
        return render(request, "upload.html", error="仅支持 JPG/PNG/WebP/GIF 图片")

    data = await file.read()
    if not data:
        return render(request, "upload.html", error="文件为空")
    if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
        return render(request, "upload.html", error=f"图片不能超过 {MAX_UPLOAD_MB}MB")

    try:
        im = Image.open(io_bytes(data))
        im.load()
        width, height = im.size
    except Exception:
        return render(request, "upload.html", error="无法识别的图片文件，请换一张")

    now = datetime.now()
    rel_dir = f"{now.year:04d}/{now.month:02d}"
    abs_dir = UPLOAD_DIR / rel_dir
    abs_dir.mkdir(parents=True, exist_ok=True)
    thumb_dir = abs_dir / "thumbs"
    thumb_dir.mkdir(exist_ok=True)

    name = uuid.uuid4().hex
    filename = f"{name}{ext}"
    file_path = abs_dir / filename
    with open(file_path, "wb") as fh:
        fh.write(data)

    thumb_name = f"{name}.webp"
    _make_thumb(data, thumb_dir / thumb_name)

    medium_dir = abs_dir / "medium"
    medium_dir.mkdir(exist_ok=True)
    medium_name = f"{name}.webp"
    _make_medium(data, medium_dir / medium_name)

    with get_db() as db:
        cur = db.execute(
            """INSERT INTO images(user_id, title, description, category, filename, thumb, medium, width, height, filesize)
               VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user["id"],
                title,
                description.strip(),
                category,
                f"{rel_dir}/{filename}",
                f"{rel_dir}/thumbs/{thumb_name}",
                f"{rel_dir}/medium/{medium_name}",
                width,
                height,
                len(data),
            ),
        )
        new_id = cur.lastrowid
    return RedirectResponse(f"/image/{new_id}", status_code=303)


def io_bytes(b):
    import io
    return io.BytesIO(b)


MEDIUM_MAX_SIDE = 1600


def _make_medium(data: bytes, dst) -> None:
    im = Image.open(io_bytes(data))
    im.thumbnail((MEDIUM_MAX_SIDE, MEDIUM_MAX_SIDE))
    if im.mode not in ("RGB", "L"):
        im = im.convert("RGBA")
    else:
        im = im.convert("RGB")
    im.save(dst, "WEBP", quality=82, method=4)


def _make_thumb(data: bytes, dst) -> None:
    im = Image.open(io_bytes(data))
    im.thumbnail((THUMB_MAX_SIDE, THUMB_MAX_SIDE))
    if im.mode not in ("RGB", "L"):
        im = im.convert("RGBA")
    else:
        im = im.convert("RGB")
    im.save(dst, "WEBP", quality=82)


@router.post("/image/{image_id}/like")
def toggle_like(request: Request, image_id: int):
    user = current_user(request)
    if not user:
        return redirect_to_login(request, f"/image/{image_id}")
    with get_db() as db:
        if not db.execute("SELECT 1 FROM images WHERE id = ?", (image_id,)).fetchone():
            return RedirectResponse("/", status_code=303)
        exists = db.execute(
            "SELECT 1 FROM likes WHERE user_id = ? AND image_id = ?", (user["id"], image_id)
        ).fetchone()
        if exists:
            db.execute("DELETE FROM likes WHERE user_id = ? AND image_id = ?", (user["id"], image_id))
        else:
            db.execute(
                "INSERT INTO likes(user_id, image_id) VALUES(?, ?)", (user["id"], image_id)
            )
    return RedirectResponse(f"/image/{image_id}", status_code=303)


@router.post("/image/{image_id}/comment")
def add_comment(
    request: Request,
    image_id: int,
    content: str = Form(""),
):
    user = current_user(request)
    if not user:
        return redirect_to_login(request, f"/image/{image_id}")
    content = content.strip()
    if content and len(content) <= 500:
        with get_db() as db:
            if not db.execute("SELECT 1 FROM images WHERE id = ?", (image_id,)).fetchone():
                return RedirectResponse("/", status_code=303)
            db.execute(
                "INSERT INTO comments(image_id, user_id, content) VALUES(?, ?, ?)",
                (image_id, user["id"], content),
            )
    return RedirectResponse(f"/image/{image_id}", status_code=303)


# ---------------- 管理员操作 ----------------

def _require_admin(request):
    user = current_user(request)
    if not user:
        return None, redirect_to_login(request, "/admin")
    if user["role"] != "admin":
        return None, RedirectResponse("/", status_code=303)
    return user, None


@router.post("/admin/pin/{image_id}")
def toggle_pin(request: Request, image_id: int):
    _u, resp = _require_admin(request)
    if resp:
        return resp
    with get_db() as db:
        db.execute("UPDATE images SET is_pinned = 1 - is_pinned WHERE id = ?", (image_id,))
    return RedirectResponse("/admin", status_code=303)


@router.api_route("/admin/background/{image_id}", methods=["GET", "POST"])
def set_background_image(request: Request, image_id: int):
    _u, resp = _require_admin(request)
    if resp:
        return resp
    with get_db() as db:
        row = db.execute(
            "SELECT filename, medium FROM images WHERE id = ?",
            (image_id,),
        ).fetchone()
        if row:
            bg_src = f"/uploads/{row['filename']}"
            db.execute(
                "INSERT INTO settings(key, value) VALUES('background_image_url', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (bg_src,),
            )
    return RedirectResponse("/admin", status_code=303)


@router.post("/admin/delete-image/{image_id}")
def delete_image(request: Request, image_id: int):
    _u, resp = _require_admin(request)
    if resp:
        return resp
    with get_db() as db:
        row = db.execute(
            "SELECT filename, thumb, medium FROM images WHERE id = ?", (image_id,)
        ).fetchone()
        if row:
            # 原图、缩略图、中图一起清理，避免留下孤儿文件
            bg_matches = {f"/uploads/{rel}" for rel in (row["filename"], row["thumb"], row["medium"]) if rel}
            for rel in (row["filename"], row["thumb"], row["medium"]):
                p = UPLOAD_DIR / rel
                if rel and p.exists() and p.is_file():
                    try:
                        p.unlink()
                    except OSError:
                        pass
            current_bg = db.execute(
                "SELECT value FROM settings WHERE key = 'background_image_url'"
            ).fetchone()
            if current_bg and current_bg["value"] in bg_matches:
                db.execute(
                    "INSERT INTO settings(key, value) VALUES('background_image_url', '') "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value"
                )
            db.execute("DELETE FROM comments WHERE image_id = ?", (image_id,))
            db.execute("DELETE FROM likes WHERE image_id = ?", (image_id,))
            db.execute("DELETE FROM images WHERE id = ?", (image_id,))
    return RedirectResponse("/admin", status_code=303)


@router.post("/admin/delete-comment/{comment_id}")
def delete_comment(request: Request, comment_id: int):
    _u, resp = _require_admin(request)
    if resp:
        return resp
    with get_db() as db:
        db.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
    return RedirectResponse("/admin", status_code=303)


@router.post("/admin/settings")
def update_settings(
    request: Request,
    default_sort: str = Form("hot"),
    background_image_choice: str = Form(""),
):
    _u, resp = _require_admin(request)
    if resp:
        return resp
    if default_sort not in ("hot", "new", "pick", "rand"):
        default_sort = "hot"
    with get_db() as db:
        background_image_url = _background_from_uploaded_choice(db, background_image_choice)
        db.execute(
            "INSERT INTO settings(key, value) VALUES('default_sort', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (default_sort,),
        )
        db.execute(
            "INSERT INTO settings(key, value) VALUES('background_image_url', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (background_image_url,),
        )
    return RedirectResponse("/admin", status_code=303)


@router.post("/logout")
def logout_post(request: Request):
    with get_db() as db:
        logout_token(db, request)
    resp = RedirectResponse("/", status_code=303)
    resp.delete_cookie(SESSION_COOKIE, path="/")
    return resp
