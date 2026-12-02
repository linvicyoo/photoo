"""
作品集發布前處理（在 GitHub Actions 上執行，不會改動倉庫裡的原始檔）
- 把倉庫複製到 _site
- photos/ 裡的照片：依手機方向轉正、長邊超過 2400px 就縮小（檔名不變）
  重新存檔時不保留 EXIF，所以網站上的照片不會帶拍攝地點等資訊
- 另外產生作品牆用的縮圖 photos/thumbs/<原檔名>.jpg（長邊 1000px）
- 寫出 thumbs.json：{ "photos/xxx.jpg": {"thumb": "...", "w": 寬, "h": 高} }
"""
import json, os, shutil
from pathlib import Path
from PIL import Image, ImageOps

SRC = Path(".")
OUT = Path("_site")
MAX_FULL, MAX_THUMB = 2400, 1000
EXTS = {".jpg", ".jpeg", ".png", ".webp"}

if OUT.exists():
    shutil.rmtree(OUT)
shutil.copytree(SRC, OUT, ignore=shutil.ignore_patterns(".git", ".github", "_site", "README.md"))

photos = OUT / "photos"
thumbs = photos / "thumbs"
thumbs.mkdir(parents=True, exist_ok=True)
index, saved = {}, 0

for f in sorted(photos.iterdir()):
    if not f.is_file() or f.suffix.lower() not in EXTS:
        continue
    try:
        before = f.stat().st_size
        im = ImageOps.exif_transpose(Image.open(f))
        fmt = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}[f.suffix.lower()]
        if fmt == "JPEG" and im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        full = im.copy()
        full.thumbnail((MAX_FULL, MAX_FULL), Image.LANCZOS)
        if fmt == "JPEG":
            full.save(f, "JPEG", quality=85, optimize=True, progressive=True)
        elif fmt == "WEBP":
            full.save(f, "WEBP", quality=85)
        else:
            full.save(f, "PNG", optimize=True)
        th = im.convert("RGB")
        th.thumbnail((MAX_THUMB, MAX_THUMB), Image.LANCZOS)
        tpath = thumbs / (f.name + ".jpg")
        th.save(tpath, "JPEG", quality=80, optimize=True, progressive=True)
        index["photos/" + f.name] = {"thumb": "photos/thumbs/" + tpath.name, "w": full.width, "h": full.height}
        saved += before - f.stat().st_size
        print(f"✓ {f.name}: {before//1024} KB → {f.stat().st_size//1024} KB，縮圖 {tpath.stat().st_size//1024} KB")
    except Exception as e:  # 讀不了的檔案（例如 HEIC）就原樣保留
        print(f"! 略過 {f.name}：{e}")

(OUT / "thumbs.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
print(f"完成：處理 {len(index)} 張，共省下約 {max(saved,0)//1024} KB")
