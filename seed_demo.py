"""初始化演示数据：管理员账号 + 示例图片/评论/收藏（可选运行）"""
import shutil
import uuid
from datetime import datetime, timedelta

from app.config import BASE_DIR, UPLOAD_DIR
from app.db import get_db, init_db
from app.security import hash_password

SRC = BASE_DIR / "app" / "static" / "img"
FILES = [
    ("sunset-wide.svg", "落日熔金，山脊线在余晖里发烫", "阿鹿", "风景", 3, 1),
    ("twilight-long.svg", "暮色像一杯调淡的葡萄汽水", "小夜", "星空", 2, 0),
    ("sakura-square.svg", "春日的风一吹，整条街都在下樱花雨", "桃子", "樱花", 4, 0),
    ("night-city.svg", "深夜的城，星星落在了高楼顶上", "小夜", "星空", 2, 0),
    ("neon-wide.svg", "霓虹在雨夜里拧开了音量", "小夜", "城市", 1, 0),
    ("galaxy-long.svg", "银河垂下来，刚好够得着你的梦", "桃子", "星空", 5, 1),
    ("ocean-square.svg", "晚霞把海面烫成金色，浪尖也在发光", "阿鹿", "海景", 1, 0),
    ("morning-hills.svg", "清晨的山丘还盖着露水做的被子", "阿鹿", "风景", 0, 0),
    ("snow-mountain.svg", "雪山安静地听了一整夜的风", "桃子", "风景", 2, 0),
]
COMMENTS = {
    "落日熔金，山脊线在余晖里发烫": ["这个配色也太温柔了吧！已经设成手机壁纸了", "山脊线那条边是绝了"],
    "银河垂下来，刚好够得着你的梦": ["这张太有氛围感了，爱了爱了", "求原图！分辨率够不够做 4K 桌面呀？", "这张是我近期最喜欢的一张！"],
    "春日的风一吹，整条街都在下樱花雨": ["好想去看真正的樱花啊"],
}


def main():
    init_db()
    with get_db() as db:
        if db.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]:
            print("已有用户，跳过账号创建（如需重置请清空 data/picwall.db）")
        else:
            users = {}
            for name, role in [("admin", "admin"), ("阿鹿", "member"), ("小夜", "member"), ("桃子", "member")]:
                cur = db.execute(
                    "INSERT INTO users(username, password_hash, role) VALUES(?, ?, ?)",
                    (name, hash_password("admin123456" if role == "admin" else "123456"), role),
                )
                users[name] = cur.lastrowid
                print(f"创建用户: {name} ({role})")
            # 图片
            now = datetime.now()
            for i, (src, title, author, cat, likes, pinned) in enumerate(FILES):
                rel_dir = "2026/08"
                abs_dir = UPLOAD_DIR / rel_dir
                abs_dir.mkdir(parents=True, exist_ok=True)
                name = uuid.uuid4().hex
                fname = f"{name}.svg"
                shutil.copy(SRC / src, abs_dir / fname)
                created = (now - timedelta(days=len(FILES) - i - 1)).strftime("%Y-%m-%d %H:%M:%S")
                cur = db.execute(
                    """INSERT INTO images(user_id, title, description, category, filename, thumb, width, height, filesize, is_pinned, created_at)
                       VALUES(?, ?, '', ?, ?, ?, 900, 1200, 2048, ?, ?)""",
                    (users[author], title, cat, f"{rel_dir}/{fname}", f"{rel_dir}/{fname}", pinned, created),
                )
                img_id = cur.lastrowid
                for _ in range(likes):
                    liker = users["桃子"] if author != "桃子" else users["小夜"]
                    db.execute(
                        "INSERT OR IGNORE INTO likes(user_id, image_id) VALUES(?, ?)", (liker, img_id)
                    )
                for txt in COMMENTS.get(title, []):
                    db.execute(
                        "INSERT INTO comments(image_id, user_id, content) VALUES(?, ?, ?)",
                        (img_id, users["小夜"], txt),
                    )
                print(f"图片: {title}")
            db.execute("INSERT OR IGNORE INTO settings(key, value) VALUES('default_sort', 'hot')")
    print("演示数据初始化完成 ✅")


if __name__ == "__main__":
    main()
