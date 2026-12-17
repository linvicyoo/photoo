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

# ── 分享預覽（LINE / FB 抓的標題、說明、預覽圖）依 data.json 寫進 index.html ──
import html, re
try:
    data = json.loads((OUT / "data.json").read_text(encoding="utf-8"))
except Exception:
    data = {}
prof, theme = data.get("profile") or {}, data.get("theme") or {}
name = " ".join(x for x in [prof.get("name", ""), prof.get("en", "")] if x).strip()
title = f"{name}｜攝影作品集" if name else "攝影作品集"
bio = (prof.get("bio") or "").strip().split("\n")[0]
desc = "　".join(x for x in [prof.get("tag", ""), bio] if x)[:110] or "攝影作品集"
repo = os.environ.get("GITHUB_REPOSITORY", "")
owner, _, rname = repo.partition("/")
site = f"https://{owner.lower()}.github.io/" + ("" if rname.lower() == f"{owner.lower()}.github.io" else f"{rname}/") if repo else ""
def first_image():
    if theme.get("hero"):
        return theme["hero"].lstrip("/")
    urls = [u for g in (data.get("batch") or []) if isinstance(g, dict) for u in (g.get("imgs") or []) if isinstance(u, str)]
    for p in (data.get("photos") or []):
        if isinstance(p, dict):
            urls += [u for u in (p.get("imgs") or []) if isinstance(u, str)] + [p.get("url") or ""]
    for u in urls:
        u = u.lstrip("/")
        if u in index:
            return u
    return ""
img = first_image()
img = index.get(img, {}).get("thumb", img) if img else ""
page = OUT / "index.html"
h = page.read_text(encoding="utf-8")
def put(key, val):
    global h
    h = re.sub(r'content="[^"]*"(\s+data-og="%s")' % key, 'content="%s"\\1' % html.escape(val, quote=True).replace("\\", "\\\\"), h)
put("title", title); put("desc", desc); put("image", site + img if (site and img) else "")
h = re.sub(r"<title>[^<]*</title>", "<title>%s</title>" % html.escape(title), h, count=1)
page.write_text(h, encoding="utf-8")
print(f"分享預覽：{title}／{desc[:30]}…／{site + img if img else '（無圖）'}")
