import math

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from ..config import PAGE_SIZE
from ..db import get_db

router = APIRouter()

render = None
redirect_to_login = None

HOT = """(
  (SELECT COUNT(*) FROM likes l WHERE l.image_id = i.id) * 2
  + (SELECT COUNT(*) FROM comments c WHERE c.image_id = i.id) * 3
  - (julianday('now','localtime') - julianday(i.created_at))
)"""

IMAGE_SELECT = f"""
  SELECT i.*, u.username,
    (SELECT COUNT(*) FROM likes l WHERE l.image_id = i.id) AS like_count,
    (SELECT COUNT(*) FROM comments c WHERE c.image_id = i.id) AS comment_count,
    {HOT} AS hot
  FROM images i JOIN users u ON u.id = i.user_id
"""


def _default_sort(db=None):
    if db is None:
        with get_db() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key='default_sort'").fetchone()
    else:
        row = db.execute("SELECT value FROM settings WHERE key='default_sort'").fetchone()
    return row["value"] if row else "hot"


def _order_by(sort: str) -> str:
    return {
        "hot": f"i.is_pinned DESC, {HOT} DESC, i.id DESC",
        "new": "i.is_pinned DESC, i.created_at DESC, i.id DESC",
        # 精选优先：先展示置顶/精选图片，其余图片按热度回退，避免与“最新”完全重复。
        "pick": f"i.is_pinned DESC, CASE WHEN i.is_pinned = 1 THEN i.created_at END DESC, {HOT} DESC, i.id DESC",
        "rand": "i.is_pinned DESC, RANDOM()",
    }.get(sort, f"i.is_pinned DESC, {HOT} DESC, i.id DESC")


@router.get("/")
def index(request: Request, category: str = "", sort: str = "", page: int = 1):
    from ..auth import current_user

    user = current_user(request)
    category = category or "全部"

    where, params = "", []
    if category != "全部":
        where = "WHERE i.category = ?"
        params.append(category)

    with get_db() as db:
        sort = sort or _default_sort(db)
        total = db.execute(f"SELECT COUNT(*) AS c FROM images i {where}", params).fetchone()["c"]
        total_pages = max(1, math.ceil(total / PAGE_SIZE))
        page = max(1, min(int(page), total_pages))
        rows = db.execute(
            f"{IMAGE_SELECT} {where} ORDER BY {_order_by(sort)} LIMIT ? OFFSET ?",
            params + [PAGE_SIZE, (page - 1) * PAGE_SIZE],
        ).fetchall()

    return render(
        request,
        "index.html",
        images=rows,
        active_cat=category,
        sort=sort,
        page=page,
        total_pages=total_pages,
        total=total,
    )


@router.get("/image/{image_id}")
def detail(request: Request, image_id: int):
    from ..auth import current_user

    user = current_user(request)
    with get_db() as db:
        img = db.execute(
            "SELECT i.*, u.username FROM images i JOIN users u ON u.id = i.user_id WHERE i.id = ?",
            (image_id,),
        ).fetchone()
        if img is None:
            return RedirectResponse("/", status_code=303)
        comments = db.execute(
            "SELECT c.*, u.username FROM comments c JOIN users u ON u.id = c.user_id WHERE c.image_id = ? ORDER BY c.id ASC",
            (image_id,),
        ).fetchall()
        like_count = db.execute(
            "SELECT COUNT(*) AS c FROM likes WHERE image_id = ?", (image_id,)
        ).fetchone()["c"]
        liked = False
        if user:
            liked = (
                db.execute(
                    "SELECT 1 FROM likes WHERE user_id = ? AND image_id = ?",
                    (user["id"], image_id),
                ).fetchone()
                is not None
            )
    return render(
        request,
        "detail.html",
        img=img,
        comments=comments,
        like_count=like_count,
        liked=liked,
    )


@router.get("/upload")
def upload_page(request: Request):
    from ..auth import current_user

    user = current_user(request)
    if not user:
        return redirect_to_login(request)
    return render(request, "upload.html")


@router.get("/login")
def login_page(request: Request, next: str = "/"):
    return render(request, "login.html", next=next, error="")


@router.get("/logout")
def logout(request: Request):
    from ..auth import logout_token

    with get_db() as db:
        logout_token(db, request)
    resp = RedirectResponse("/", status_code=303)
    resp.delete_cookie("pw_session", path="/")
    return resp


@router.get("/admin")
def admin(request: Request):
    from ..auth import current_user

    user = current_user(request)
    if not user:
        return redirect_to_login(request)
    if user["role"] != "admin":
        return RedirectResponse("/", status_code=303)
    with get_db() as db:
        img_count = db.execute("SELECT COUNT(*) AS c FROM images").fetchone()["c"]
        comment_count = db.execute("SELECT COUNT(*) AS c FROM comments").fetchone()["c"]
        user_count = db.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
        disk_used = db.execute("SELECT COALESCE(SUM(filesize),0) AS s FROM images").fetchone()["s"]
        images = db.execute(IMAGE_SELECT + " ORDER BY i.id DESC LIMIT 30").fetchall()
        background_images = db.execute(IMAGE_SELECT + " ORDER BY i.id DESC LIMIT 100").fetchall()
        comments = db.execute(
            """SELECT c.*, u.username, i.title AS image_title
               FROM comments c
               JOIN users u ON u.id = c.user_id
               JOIN images i ON i.id = c.image_id
               ORDER BY c.id DESC LIMIT 30"""
        ).fetchall()
        users = db.execute(
            """SELECT u.*,
                 (SELECT COUNT(*) FROM images i WHERE i.user_id = u.id) AS upload_count,
                 (SELECT COUNT(*) FROM comments c WHERE c.user_id = u.id) AS comment_count
               FROM users u ORDER BY u.id"""
        ).fetchall()
        default_sort = _default_sort(db)
    return render(
        request,
        "admin.html",
        img_count=img_count,
        comment_count=comment_count,
        user_count=user_count,
        disk_used=disk_used,
        images=images,
        background_images=background_images,
        comments=comments,
        users=users,
        default_sort=default_sort,
    )
