"""为已有图片生成 medium WebP 并更新数据库(可选运行)"""
import io
from pathlib import Path

from PIL import Image

from app.config import UPLOAD_DIR
from app.db import get_db

MAX = 1600


def make_medium(data, dst):
    im = Image.open(io.BytesIO(data))
    im.thumbnail((MAX, MAX))
    if im.mode not in ("RGB", "L"):
        im = im.convert("RGBA")
    else:
        im = im.convert("RGB")
    im.save(dst, "WEBP", quality=82, method=4)


def main():
    count = 0
    with get_db() as db:
        for row in db.execute("SELECT id, filename, medium FROM images"):
            if row["medium"]:
                continue
            src = UPLOAD_DIR / row["filename"]
            if not src.exists():
                continue
            medium_dir = src.parent / "medium"
            medium_dir.mkdir(exist_ok=True)
            dst = medium_dir / (src.stem + ".webp")
            data = src.read_bytes()
            make_medium(data, dst)
            db.execute(
                "UPDATE images SET medium = ? WHERE id = ?",
                (str(Path("2026/08") / "medium" / dst.name), row["id"]),
            )
            print(f"已生成: {row['filename']} -> {dst} ({dst.stat().st_size//1024}KB)")
            count += 1
    print(f"完成，共处理 {count} 张")


if __name__ == "__main__":
    main()
