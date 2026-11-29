"""개인연구 PDF를 사이트에 넣는 스크립트.

새 연구 추가:
  python -I tools/build.py "PDF경로" --slug height-threshold --date 2026-11-11 \
      --type "연구보고서" --title "제목" --sub "부제" --fig "16~18세|설명" --fig "15~25%|설명"

이미 있는 연구 다시 만들기(PDF 교체 등): python -I tools/build.py "새 PDF" --slug first-dating
화면 틀(tools/viewer.html)만 바꾼 뒤 전부 다시 쓰기: python -I tools/build.py --rebuild-all

하는 일: <slug>/paper.pdf 복사, 쪽마다 pages/pNN.webp, 목록 표지 cover.webp,
공유 미리보기 og.png, 보기 화면 <slug>/index.html 생성, papers.json 갱신.
"""
import argparse
import hashlib
import html
import json
import re
import shutil
import sys
import time
from pathlib import Path

import pymupdf
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://sunlitkoreakorea.github.io/research/"
DATA = ROOT / "papers.json"
PAGE_W = 1700   # 쪽 그림 가로(px), 화면 900px x 2배 밀도
COVER_W = 900


def load():
    return json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else []


def save(items):
    items.sort(key=lambda p: p["date"], reverse=True)
    DATA.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def to_rgb(pix):
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def render(pdf_path, out):
    doc = pymupdf.open(pdf_path)
    pages = out / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    for f in pages.glob("p*.webp"):
        f.unlink()
    sizes = []
    for i, page in enumerate(doc):
        z = PAGE_W / page.rect.width
        img = to_rgb(page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False))
        img.save(pages / f"p{i + 1:02d}.webp", "WEBP", quality=88, method=6)
        sizes.append([img.width, img.height])

    p0 = doc[0]
    z = COVER_W / p0.rect.width
    to_rgb(p0.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)).save(out / "cover.webp", "WEBP", quality=86, method=6)

    w = p0.rect.width
    x0, x1 = w * 0.11, w * 0.89
    y0 = p0.rect.height * 0.043
    clip = pymupdf.Rect(x0, y0, x1, y0 + (x1 - x0) * 630 / 1200)
    z = 1200 / (x1 - x0)
    og = to_rgb(p0.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=clip, alpha=False))
    og.crop((0, 0, 1200, min(630, og.height))).save(out / "og.png", optimize=True)
    return sizes


def write_viewer(p):
    out = ROOT / p["slug"]
    tpl = (ROOT / "tools" / "viewer.html").read_text(encoding="utf-8")
    css_v = hashlib.md5((ROOT / "assets" / "style.css").read_bytes()).hexdigest()[:8]
    e = lambda s: html.escape(str(s), quote=True)
    y, m, d = p["date"].split("-")
    date_txt = f"{y}. {int(m)}. {int(d)}."
    imgs = []
    for i, (w, h) in enumerate(p["sizes"]):
        lazy = "" if i < 2 else ' loading="lazy"'
        imgs.append(
            f'  <div class="sheet" id="p{i + 1}"><img src="pages/p{i + 1:02d}.webp?v={p["v"]}" '
            f'width="{w}" height="{h}" alt="{i + 1}쪽"{lazy} decoding="async"></div>'
        )
    desc = p["title"] + (f" — {p['sub']}" if p.get("sub") else "")
    rep = {
        "TITLE": e(p["title"]),
        "DESC": e(desc),
        "AUTHOR": e(p.get("author", "")),
        "SITE": SITE,
        "SLUG": e(p["slug"]),
        "V": css_v,
        "META": e(f"{p['type']}  /  {date_txt}  /  {p.get('author', '')}"),
        "COUNT": str(len(p["sizes"])),
        "FILENAME": e(p["title"] + ".pdf"),
        "PAGES": "\n".join(imgs),
        "ALT": (
            f'<a class="btn txt" href="../{e(p["alt"]["slug"])}/" title="{e(p["alt"]["label"])}" lang="{e(p["alt"].get("lang", ""))}">'
            '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z"/></svg>'
            f'<span>{e(p["alt"]["label"])}</span></a>'
        ) if p.get("alt") else "",
        "LANG": e(p.get("lang", "ko")),
    }
    for k, v in rep.items():
        tpl = tpl.replace("{{" + k + "}}", v)
    (out / "index.html").write_text(tpl, encoding="utf-8")
    # 목록 화면도 같은 CSS 버전을 쓰게 맞춤 (Pages 10분 캐시 때문에 옛 CSS가 섞이지 않도록)
    home = ROOT / "index.html"
    s = home.read_text(encoding="utf-8")
    s2 = re.sub(r'assets/style\.css\?v=[\w]+', f"assets/style.css?v={css_v}", s)
    if s2 != s:
        home.write_text(s2, encoding="utf-8")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", nargs="?")
    ap.add_argument("--slug")
    ap.add_argument("--date")
    ap.add_argument("--type")
    ap.add_argument("--title")
    ap.add_argument("--sub")
    ap.add_argument("--author")
    ap.add_argument("--fig", action="append", help="'숫자|설명' 형식, 여러 번 가능")
    ap.add_argument("--lang", help="문서 언어 (ko, en 등)")
    ap.add_argument("--alt", help="다른 언어판 'slug|버튼 글자|언어' (예: height-en|English|en)")
    ap.add_argument("--hidden", action="store_true", help="목록 카드에서 숨김 (다른 언어판처럼 alt로만 들어가는 판)")
    ap.add_argument("--rebuild-all", action="store_true")
    a = ap.parse_args()

    items = load()
    if a.rebuild_all:
        for p in items:
            write_viewer(p)
            print("다시 씀:", p["slug"])
        return

    if not a.slug:
        sys.exit("--slug 가 필요합니다")
    cur = next((p for p in items if p["slug"] == a.slug), None)
    p = dict(cur or {"slug": a.slug, "author": "이서준", "sub": "", "figs": []})
    for k in ("date", "type", "title", "sub", "author"):
        if getattr(a, k) is not None:
            p[k] = getattr(a, k)
    if a.fig:
        p["figs"] = [f.split("|", 1) for f in a.fig]
    if a.lang:
        p["lang"] = a.lang
    if a.alt:
        parts = a.alt.split("|")
        p["alt"] = {"slug": parts[0], "label": parts[1] if len(parts) > 1 else parts[0], "lang": parts[2] if len(parts) > 2 else ""}
    if a.hidden:
        p["hidden"] = True
    missing = [k for k in ("date", "type", "title") if not p.get(k)]
    if missing:
        sys.exit("새 연구에는 다음이 필요합니다: " + ", ".join("--" + k for k in missing))

    out = ROOT / a.slug
    out.mkdir(exist_ok=True)
    dst = out / "paper.pdf"
    if a.pdf:
        if Path(a.pdf).resolve() != dst.resolve():
            shutil.copyfile(a.pdf, dst)
    elif not dst.exists():
        sys.exit("PDF 경로가 필요합니다")

    p["sizes"] = render(dst, out)
    p["pages"] = len(p["sizes"])
    p["kb"] = round(dst.stat().st_size / 1024)
    p["v"] = time.strftime("%y%m%d%H%M")
    write_viewer(p)

    items = [x for x in items if x["slug"] != a.slug] + [p]
    save(items)
    print(f"완료: {a.slug} ({p['pages']}쪽, PDF {p['kb']}KB)")


if __name__ == "__main__":
    main()
