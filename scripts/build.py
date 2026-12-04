#!/usr/bin/env python3
"""Build the static site into docs/. No third-party packages required."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "content"
STATIC = ROOT / "static"
DOCS = ROOT / "docs"

SITE_ORIGIN = "https://okaku1001.github.io/bamang-dadao"
ASSET_Q = ""


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def parse_frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}, text
    raw = text[4:end]
    body = text[end + 5 :]
    meta: dict = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        meta[key.strip()] = val.strip()
    return meta, body


def escape(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


INLINE_HTML_RE = re.compile(r"(<a\s[^>]+>.*?</a>|<em>.*?</em>|<strong>.*?</strong>|<code>.*?</code>)", re.I)


def inline(text: str) -> str:
    """Markdown inline, leaving existing simple HTML tags alone."""
    parts = INLINE_HTML_RE.split(text)
    out = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            out.append(part)
            continue
        # images not used; links, bold, italic
        def link(m: re.Match) -> str:
            return f'<a href="{m.group(2)}">{m.group(1)}</a>'

        part = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, part)
        part = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", part)
        part = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", part)
        out.append(part)
    return "".join(out)


HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)(?:\s+\{#([a-zA-Z0-9_-]+)\})?\s*$")


def slugify(title: str) -> str:
    s = re.sub(r"[\s《》「」“”‘’：:，,。、？！!；;（）()—–\-·]+", "", title)
    return s or "section"


def md_to_html(src: str) -> tuple[str, list[dict]]:
    """Convert a constrained Markdown subset. Raw HTML blocks pass through."""
    text = src.replace("\r\n", "\n").strip("\n")
    blocks: list[str] = []
    toc: list[dict] = []
    buf: list[str] = []
    i = 0
    lines = text.split("\n")

    def flush_para() -> None:
        nonlocal buf
        if not buf:
            return
        chunk = "\n".join(buf).strip()
        buf = []
        if not chunk:
            return
        if chunk.startswith("<") and chunk.endswith(">"):
            blocks.append(chunk)
            return
        blocks.append(f"<p>{inline(chunk)}</p>")

    while i < len(lines):
        line = lines[i]
        if line.strip() == "":
            flush_para()
            i += 1
            continue
        m = HEADING_RE.match(line)
        if m:
            flush_para()
            level = len(m.group(1))
            title = m.group(2).strip()
            hid = m.group(3) or slugify(title)
            # title may contain markdown
            title_html = inline(title)
            blocks.append(f'<h{level} id="{escape(hid)}">{title_html}</h{level}>')
            if level == 2:
                toc.append({"id": hid, "title": re.sub(r"<[^>]+>", "", title_html)})
            i += 1
            continue
        if line.startswith("<"):
            flush_para()
            raw = [line]
            i += 1
            # gather until a blank line after a line that looks like a closing tag,
            # or until the HTML block is self-contained
            if not re.search(r"</[a-zA-Z]+>\s*$", line) and not line.rstrip().endswith("/>"):
                while i < len(lines):
                    raw.append(lines[i])
                    if re.search(r"</(figure|div|section|aside|blockquote)>\s*$", lines[i], re.I):
                        i += 1
                        break
                    i += 1
            blocks.append("\n".join(raw))
            continue
        if re.match(r"^[-*]\s+", line):
            flush_para()
            items = []
            while i < len(lines) and re.match(r"^[-*]\s+", lines[i]):
                items.append("<li>" + inline(re.sub(r"^[-*]\s+", "", lines[i])) + "</li>")
                i += 1
            blocks.append("<ul>" + "".join(items) + "</ul>")
            continue
        buf.append(line)
        i += 1
    flush_para()
    return "\n".join(blocks), toc


def depth_of(out_rel: str) -> int:
    """essays/x/index.html -> 2; index.html -> 0; about/index.html -> 1."""
    parts = Path(out_rel).parts
    return max(0, len(parts) - 1)


def prefix(depth: int) -> str:
    return "" if depth == 0 else "../" * depth


def href(depth: int, target: str) -> str:
    target = target.lstrip("/")
    return prefix(depth) + target



CN_ORD = "一二三四五六七八九十"


def cn_ordinal(n: int) -> str:
    if 1 <= n <= 10:
        return CN_ORD[n - 1]
    return str(n)


def social_head(title: str, description: str, canonical: str) -> str:
    image = f"{SITE_ORIGIN}/assets/img/og-card.png"
    return f"""  <meta property="og:type" content="website">
  <meta property="og:site_name" content="巴芒大道">
  <meta property="og:title" content="{escape(title)}">
  <meta property="og:description" content="{escape(description)}">
  <meta property="og:url" content="{escape(canonical)}">
  <meta property="og:image" content="{escape(image)}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="巴芒大道">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{escape(title)}">
  <meta name="twitter:description" content="{escape(description)}">
  <meta name="twitter:image" content="{escape(image)}">
"""


def rel_adjacent(prev_url: str = "", next_url: str = "") -> str:
    bits = []
    if prev_url:
        bits.append(f'  <link rel="prev" href="{escape(prev_url)}">')
    if next_url:
        bits.append(f'  <link rel="next" href="{escape(next_url)}">')
    return "\n".join(bits)


def essay_place(seq: list[dict], slug: str) -> tuple[str, str, str]:
    """Kicker with path position, plus absolute prev/next URLs."""
    idx = next((i for i, item in enumerate(seq) if item["slug"] == slug), -1)
    if idx < 0:
        return '<p class="article-kicker">讲解</p>', "", ""
    kicker = (
        '<p class="article-kicker">讲解'
        f'<span class="kicker-place">主题小径 其{cn_ordinal(idx + 1)}</span></p>'
    )
    prev_url = f"{SITE_ORIGIN}/{seq[idx - 1]['href']}" if idx > 0 else ""
    next_url = f"{SITE_ORIGIN}/{seq[idx + 1]['href']}" if idx + 1 < len(seq) else ""
    return kicker, prev_url, next_url


def person_adjacent(people: list[dict], slug: str) -> tuple[str, str]:
    idx = next((i for i, person in enumerate(people) if person.get("slug") == slug), -1)
    if idx < 0:
        return "", ""
    prev_url = (
        f"{SITE_ORIGIN}/people/{people[idx - 1]['slug']}/" if idx > 0 else ""
    )
    next_url = (
        f"{SITE_ORIGIN}/people/{people[idx + 1]['slug']}/"
        if idx + 1 < len(people)
        else ""
    )
    return prev_url, next_url


def render_base(
    *,
    title: str,
    description: str,
    depth: int,
    body_class: str,
    nav_id: str,
    content: str,
    canonical: str,
    essay_id: str = "",
    toc: list[dict] | None = None,
    extra_head: str = "",
) -> str:
    p = prefix(depth)
    nav_items = [
        ("essay", href(depth, "essays/mai-gu-piao-jiu-shi-mai-gong-si/"), "开始阅读"),
        ("themes", href(depth, "themes/"), "主题"),
        ("people", href(depth, "people/"), "三人"),
        ("years", href(depth, "years/"), "年表"),
        ("about", href(depth, "about/"), "关于"),
    ]
    nav_html = []
    for nid, url, label in nav_items:
        cur = ' aria-current="page"' if nid == nav_id else ""
        nav_html.append(f'<a href="{url}"{cur}>{label}</a>')
    toc_btn = ""
    if toc:
        toc_btn = '<button type="button" class="toc-btn" aria-controls="toc" aria-expanded="false">目录</button>'

    progress = ""
    if essay_id:
        progress = '<div class="progress" aria-hidden="true"><i id="progress-bar"></i></div>'

    essay_attr = f' data-essay-id="{escape(essay_id)}"' if essay_id else ""

    return f"""<!DOCTYPE html>
<html lang="zh-Hans">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)}</title>
  <meta name="description" content="{escape(description)}">
  <link rel="canonical" href="{escape(canonical)}">
  <link rel="stylesheet" href="{p}assets/css/site.css{ASSET_Q}">
  <link rel="icon" href="{p}assets/img/lamp.svg{ASSET_Q}" type="image/svg+xml">
  <meta name="theme-color" content="#bdc6c1">
{social_head(title, description, canonical)}
  {extra_head}
  <script>document.documentElement.classList.add("js");</script>
</head>
<body class="{body_class}"{essay_attr}>
  <a class="skip" href="#main">跳到正文</a>
  {progress}
  <header class="site-head">
    <div class="site-head-inner">
      <a class="brand" href="{p}">
        <span class="lamp" aria-hidden="true"></span>
        <span class="brand-name">巴芒大道</span>
      </a>
      <nav class="nav" aria-label="全站">
        {"".join(nav_html)}
        {toc_btn}
      </nav>
    </div>
  </header>
  <main id="main">
    {content}
  </main>
  <footer class="site-foot">
    <div class="site-foot-inner">
      <p>巴芒大道是学习兼纪念站，不是投资建议，也不代表巴菲特、芒格、段永平或伯克希尔的立场。公开页只用短引文，并标明说话人、年份或场合与出处。</p>
      <p><a href="{href(depth, "about/")}">关于与来源</a></p>
    </div>
  </footer>
  <script src="{p}assets/js/reader.js{ASSET_Q}"></script>
</body>
</html>
"""


def toc_html(toc: list[dict]) -> str:
    items = "".join(
        f'<li><a href="#{escape(item["id"])}">{escape(item["title"])}</a></li>'
        for item in toc
    )
    return f"""<nav class="toc" id="toc" aria-label="本篇目录">
  <div class="toc-head">
    <h2>本篇目录</h2>
    <button type="button" class="toc-close" aria-label="关闭目录">关闭</button>
  </div>
  <ol>{items}</ol>
</nav>"""


def pill(status: str) -> str:
    """Only mark paths not yet written; open ones need no status chrome."""
    if status == "open":
        return ""
    return '<span class="pill soon">将展开</span>'


def essay_sequence(site: dict) -> list[dict]:
    """Theme order, not filesystem order, so 沿路 follows the path as listed."""
    seq = []
    for theme in site["themes"]:
        href_path = theme.get("href") or ""
        if theme.get("status") != "open" or not href_path.startswith("essays/"):
            continue
        slug = href_path.strip("/").split("/")[-1]
        seq.append({"slug": slug, "title": theme["title"], "href": href_path})
    return seq


def essay_trail(seq: list[dict], current_slug: str, depth: int) -> str:
    idx = next((i for i, item in enumerate(seq) if item["slug"] == current_slug), -1)
    if idx < 0:
        return ""
    blocks = [
        '<nav class="essay-trail" aria-label="前后篇目">',
        '<p class="trail-sign" aria-hidden="true"><span class="lamp"></span></p>',
    ]
    if idx + 1 < len(seq):
        nxt = seq[idx + 1]
        blocks.append(
            f'<p class="trail-next"><span class="label">下一篇</span> '
            f'<a href="{href(depth, nxt["href"])}">{escape(nxt["title"])}</a></p>'
        )
    else:
        blocks.append(
            '<p class="trail-next"><span class="label">这一条小径</span> <span class="trail-close">已经走到最后一篇。</span></p>'
        )
    more = []
    if idx > 0:
        prev = seq[idx - 1]
        more.append(
            f'<a href="{href(depth, prev["href"])}">上一篇：{escape(prev["title"])}</a>'
        )
    more.append(f'<a href="{href(depth, "themes/")}">主题小径</a>')
    blocks.append(f'<p class="trail-more">{" · ".join(more)}</p></nav>')
    return "".join(blocks)


def person_trail(people: list[dict], current_slug: str, depth: int) -> str:
    """Buffett → Munger → Duan, typographic, same contract as the theme path."""
    idx = next((i for i, p in enumerate(people) if p.get("slug") == current_slug), -1)
    if idx < 0:
        return ""
    blocks = ['<nav class="essay-trail" aria-label="前后人物">']
    if idx + 1 < len(people):
        nxt = people[idx + 1]
        blocks.append(
            f'<p class="trail-next"><span class="label">下一位</span> '
            f'<a href="{href(depth, "people/" + nxt["slug"] + "/")}">{escape(nxt["name"])}</a></p>'
        )
    else:
        blocks.append(
            '<p class="trail-next"><span class="label">三人</span>已经走到最后一位。</p>'
        )
    more = []
    if idx > 0:
        prev = people[idx - 1]
        more.append(
            f'<a href="{href(depth, "people/" + prev["slug"] + "/")}">上一位：{escape(prev["name"])}</a>'
        )
    more.append(f'<a href="{href(depth, "people/")}">三人</a>')
    blocks.append(f'<p class="trail-more">{" · ".join(more)}</p></nav>')
    return "".join(blocks)


def archival_print(
    *,
    src: str,
    width: int,
    height: int,
    who: str,
    alt: str,
    meta: str,
    source_html: str,
) -> str:
    """Archival print at yearbook scale. Do not upscale in CSS."""
    meta_html = escape(meta).replace(
        "非历史照片", '<span class="nowrap">非历史照片</span>'
    ).replace(
        "毕业年鉴", '<span class="nowrap">毕业年鉴</span>'
    )
    return f"""<figure class="print">
        <img src="{src}" width="{width}" height="{height}" alt="{escape(alt)}">
        <figcaption>
          <span class="print-who">{escape(who)}</span>
          <span class="print-meta">{meta_html}</span>
          {source_html}
        </figcaption>
      </figure>"""


def buffett_print(src: str) -> str:
    """1947 yearbook portrait. Do not upscale in CSS."""
    return archival_print(
        src=src,
        width=390,
        height=478,
        who="沃伦·巴菲特",
        alt="沃伦·巴菲特，1947 年华盛顿伍德罗·威尔逊高中毕业年鉴肖像",
        meta="1947 年，华盛顿 Woodrow Wilson 高中毕业年鉴",
        source_html='<a class="print-source" href="https://commons.wikimedia.org/wiki/File:Warren_Buffett%27s_Senior_Yearbook_photo.jpg">来源：公有领域</a>',
    )


def munger_print(src: str, about_href: str) -> str:
    """Generated archival-yearbook-style portrait. Must be labeled as generated, not a historical photo."""
    return archival_print(
        src=src,
        width=390,
        height=478,
        who="查理·芒格",
        alt="查理·芒格的生成图像：1940 年代美国年鉴风青年胸像，非历史照片",
        meta="生成图像：1940 年代年鉴风青年胸像，非历史照片",
        source_html=f'<a class="print-source" href="{about_href}">本站生成，仅作纪念陈列</a>',
    )


def build_home(site: dict) -> str:
    depth = 0
    doors = []
    for person in site["people"]:
        url = href(depth, f"people/{person['slug']}/")
        doors.append(
            f'<li><a href="{url}"><span class="door-name">{escape(person["name"])}</span>'
            f'<span class="door-line">{escape(person["line"])}</span></a></li>'
        )
    paths = []
    for t in site["themes"]:
        head = escape(t["title"])
        if t["status"] == "open" and t.get("href"):
            title = f'<a href="{href(depth, t["href"])}">{head}</a>'
        else:
            title = f'<span class="title-static">{head}</span>'
        paths.append(
            f'<li><div class="path-head">{title}{pill(t["status"])}</div>'
            f'<p class="path-blurb">{escape(t["blurb"])}</p></li>'
        )
    portraits = (
        '<div class="arrival-prints">'
        + buffett_print(href(depth, "assets/img/portraits/buffett-1947-yearbook.jpg"))
        + munger_print(
            href(depth, "assets/img/portraits/munger-young-yearbook-generated.jpg"),
            href(depth, "about/#portraits"),
        )
        + "</div>"
    )
    aim_html = (
        escape(site["aim"])
        .replace("讲清楚", '<span class="nowrap">讲清楚</span>')
        .replace(
            "并指回可⁠核的出处。",
            '<span class="nowrap">并指回可⁠核的出处。</span>',
        )
    )
    content = f"""
    <div class="arrival">
      {portraits}
      <div class="arrival-copy">
        <p class="kicker"><span class="lamp" aria-hidden="true"></span>学习 · 纪念</p>
        <h1>巴芒大道</h1>
        <p class="aim">{aim_html}</p>
        <div class="start">
          <p class="label">从这里读起</p>
          <p><a href="{href(depth, "essays/mai-gu-piao-jiu-shi-mai-gong-si/")}">买股票就是买公司</a></p>
          <p class="start-more muted">再沿下面已经写成的主题小径走下去。</p>
        </div>
        <div class="resume" id="resume-slot" hidden>
          <p class="label">继续阅读</p>
          <p><a href="{href(depth, "essays/mai-gu-piao-jiu-shi-mai-gong-si/")}">买股票就是买公司</a></p>
          <p class="resume-meta muted"></p>
        </div>
      </div>
    </div>
    <div class="sheet">
    <div class="home">
      <p class="section-label">三人</p>
      <ul class="doors">{"".join(doors)}</ul>
      <p class="section-label">主题小径</p>
      <ul class="paths">{"".join(paths)}</ul>
      <p class="home-more"><a href="{href(depth, "years/")}">关键年份</a> · <a href="{href(depth, "about/")}">关于与来源</a></p>
    </div>
    </div>
    """
    return render_base(
        title="巴芒大道",
        description=site["aim"],
        depth=0,
        body_class="page-home",
        nav_id="home",
        content=content,
        canonical=f"{SITE_ORIGIN}/",
    )


def build_essay(meta: dict, body_html: str, toc: list[dict], seq: list[dict] | None = None) -> str:
    depth = 2
    seq = seq or []
    first_slug = seq[0]["slug"] if seq else meta["slug"]
    nav_id = "essay" if meta["slug"] == first_slug else "themes"
    trail = essay_trail(seq, meta["slug"], depth)
    kicker, prev_url, next_url = essay_place(seq, meta["slug"])
    content = f"""
    <div class="essay-layout">
      {toc_html(toc)}
      <div class="sheet">
      <article class="article">
        {kicker}
        <h1>{escape(meta["title"])}</h1>
        <p class="lead">{escape(meta.get("summary") or meta.get("description") or "")}</p>
        <div class="prose">
          {body_html}
        </div>
        {trail}
      </article>
      </div>
    </div>
    """
    return render_base(
        title=f"{meta['title']} · 巴芒大道",
        description=meta.get("description") or "",
        depth=depth,
        body_class="page-essay",
        nav_id=nav_id,
        content=content,
        canonical=f"{SITE_ORIGIN}/essays/{meta['slug']}/",
        essay_id=meta["slug"],
        toc=toc,
        extra_head=rel_adjacent(prev_url, next_url),
    )


def build_page(meta: dict, body_html: str, extra: str, depth: int, nav_id: str, path: str) -> str:
    lead = meta.get("description") or ""
    lead_html = f'<p class="lead">{escape(lead)}</p>' if lead else ""
    content = f"""
    <div class="sheet">
      <article class="page">
        <h1>{escape(meta["title"])}</h1>
        {lead_html}
        <div class="prose">
          {body_html}
        </div>
        {extra}
      </article>
    </div>
    """
    return render_base(
        title=f"{meta['title']} · 巴芒大道",
        description=lead,
        depth=depth,
        body_class=f"page-inner page-{nav_id}",
        nav_id=nav_id,
        content=content,
        canonical=f"{SITE_ORIGIN}/{path}",
    )


def themes_extra(site: dict, depth: int) -> str:
    items = []
    for t in site["themes"]:
        if t["status"] == "open" and t.get("href"):
            title = f'<a class="title" href="{href(depth, t["href"])}">{escape(t["title"])}</a>'
        else:
            title = escape(t["title"])
        mark = pill(t["status"])
        head = f"<h2>{title} {mark}</h2>" if mark else f"<h2>{title}</h2>"
        items.append(f'<li>{head}<p class="muted">{escape(t["blurb"])}</p></li>')
    note = (
        '<p class="muted afterword">帕伯莱只作为实践对照出现在已写成的讲解里，'
        "不并列为第四条主线。对照性的仓位判断，已在「持有，以及普通人的路径」里分开写。</p>"
    )
    return f'<ol class="theme-list">{"".join(items)}</ol>{note}'


def years_extra(site: dict, depth: int) -> str:
    items = []
    for y in site["years"]:
        title = escape(y["title"])
        if y.get("href"):
            title = f'<a href="{href(depth, y["href"])}">{title}</a>'
        src = ""
        if y.get("source"):
            src = f' <a href="{escape(y["source"])}">{escape(y.get("source_label") or "出处")}</a>'
        items.append(
            f'<li><div class="y">{escape(y["year"])}</div><div>'
            f"<h2>{title}</h2><p>{escape(y['text'])}{src}</p></div></li>"
        )
    return f'<ol class="year-list">{"".join(items)}</ol>'


def people_index_extra(site: dict, depth: int) -> str:
    items = []
    for person in site["people"]:
        url = href(depth, f"people/{person['slug']}/")
        items.append(
            f'<li><h2><a href="{url}">{escape(person["name"])}</a></h2>'
            f'<p class="role">{escape(person["line"])}</p></li>'
        )
    return f'<ul class="people-index">{"".join(items)}</ul>'


def person_page(meta: dict, body_html: str, people: list[dict] | None = None) -> str:
    role = meta.get("role") or ""
    lead = f'<p class="lead">{escape(role)}</p>' if role else ""
    en = meta.get("name_en") or ""
    kicker = f'<p class="article-kicker">{escape(en)}</p>' if en else ""
    depth = 2
    portrait = ""
    person_class = "page-inner page-people"
    if meta.get("slug") == "buffett":
        portrait = buffett_print(href(depth, "assets/img/portraits/buffett-1947-yearbook.jpg"))
        person_class += " page-person-buffett"
    elif meta.get("slug") == "munger":
        portrait = munger_print(
            href(depth, "assets/img/portraits/munger-young-yearbook-generated.jpg"),
            href(depth, "about/#portraits"),
        )
        person_class += " page-person-munger"
    trail = person_trail(people or [], meta["slug"], depth)
    prev_url, next_url = person_adjacent(people or [], meta["slug"])
    content = f"""
    <div class="sheet">
      <article class="page">
        {portrait}
        {kicker}
        <h1>{escape(meta["title"])}</h1>
        {lead}
        <div class="prose">
          {body_html}
        </div>
        {trail}
      </article>
    </div>
    """
    return render_base(
        title=f"{meta['title']} · 巴芒大道",
        description=meta.get("description") or role,
        depth=depth,
        body_class=person_class,
        nav_id="people",
        content=content,
        canonical=f"{SITE_ORIGIN}/people/{meta['slug']}/",
        extra_head=rel_adjacent(prev_url, next_url),
    )


def build_404() -> str:
    content = """
    <div class="sheet">
    <div class="home">
      <p class="kicker"><span class="lamp" aria-hidden="true"></span>此页不存在</p>
      <h1>没有这一页</h1>
      <p class="aim">它可能还没写，也可能地址写错了。可以从首页重新走，或从总纲和<span class="nowrap">主题小径再进</span>。</p>
      <div class="start">
        <p class="label">回到入口</p>
        <p><a href="./">巴芒大道</a></p>
        <p class="start-more muted"><a href="./essays/mai-gu-piao-jiu-shi-mai-gong-si/">买股票就是买公司</a> · <a href="./themes/">主题小径</a></p>
      </div>
    </div>
    </div>
    """
    # 404 is at site root; links use ./
    html = render_base(
        title="没有这一页 · 巴芒大道",
        description="此页不存在。",
        depth=0,
        body_class="page-home page-missing",
        nav_id="",
        content=content,
        canonical=f"{SITE_ORIGIN}/404.html",
    )
    return html


def sitemap(urls: list[str]) -> str:
    items = "\n".join(f"  <url><loc>{escape(u)}</loc></url>" for u in urls)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{items}\n</urlset>\n"
    )


def main() -> None:
    site = json.loads(read(CONTENT / "site.json"))

    if DOCS.exists():
        for child in DOCS.iterdir():
            if child.name == ".git":
                continue
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()
    else:
        DOCS.mkdir(parents=True)

    assets = DOCS / "assets"
    shutil.copytree(STATIC / "css", assets / "css")
    shutil.copytree(STATIC / "js", assets / "js")
    shutil.copytree(STATIC / "img", assets / "img")

    global ASSET_Q
    digest = hashlib.md5()
    for f in (STATIC / "css" / "site.css", STATIC / "js" / "reader.js", STATIC / "img" / "lamp.svg"):
        digest.update(f.read_bytes())
    ASSET_Q = "?v=" + digest.hexdigest()[:8]

    urls = [f"{SITE_ORIGIN}/"]
    write(DOCS / "index.html", build_home(site))

    seq = essay_sequence(site)
    for essay_path in sorted((CONTENT / "essays").glob("*.md")):
        meta, body = parse_frontmatter(read(essay_path))
        body_html, toc = md_to_html(body)
        write(
            DOCS / "essays" / meta["slug"] / "index.html",
            build_essay(meta, body_html, toc, seq),
        )
        urls.append(f"{SITE_ORIGIN}/essays/{meta['slug']}/")

    # standard pages
    about_meta, about_body = parse_frontmatter(read(CONTENT / "pages" / "about.md"))
    about_html, _ = md_to_html(about_body)
    write(DOCS / "about" / "index.html", build_page(about_meta, about_html, "", 1, "about", "about/"))
    urls.append(f"{SITE_ORIGIN}/about/")

    themes_meta, themes_body = parse_frontmatter(read(CONTENT / "pages" / "themes.md"))
    themes_html, _ = md_to_html(themes_body)
    write(
        DOCS / "themes" / "index.html",
        build_page(themes_meta, themes_html, themes_extra(site, 1), 1, "themes", "themes/"),
    )
    urls.append(f"{SITE_ORIGIN}/themes/")

    years_meta, years_body = parse_frontmatter(read(CONTENT / "pages" / "years.md"))
    years_html, _ = md_to_html(years_body)
    write(
        DOCS / "years" / "index.html",
        build_page(years_meta, years_html, years_extra(site, 1), 1, "years", "years/"),
    )
    urls.append(f"{SITE_ORIGIN}/years/")

    people_meta, people_body = parse_frontmatter(read(CONTENT / "pages" / "people.md"))
    people_html, _ = md_to_html(people_body)
    write(
        DOCS / "people" / "index.html",
        build_page(people_meta, people_html, people_index_extra(site, 1), 1, "people", "people/"),
    )
    urls.append(f"{SITE_ORIGIN}/people/")

    for person_file in sorted((CONTENT / "people").glob("*.md")):
        pmeta, pbody = parse_frontmatter(read(person_file))
        phtml, _ = md_to_html(pbody)
        write(DOCS / "people" / pmeta["slug"] / "index.html", person_page(pmeta, phtml, site["people"]))
        urls.append(f"{SITE_ORIGIN}/people/{pmeta['slug']}/")

    write(DOCS / "404.html", build_404())
    write(DOCS / "sitemap.xml", sitemap(urls))
    write(
        DOCS / "robots.txt",
        f"User-agent: *\nAllow: /\nSitemap: {SITE_ORIGIN}/sitemap.xml\n",
    )
    write(DOCS / ".nojekyll", "")
    write(
        DOCS / "llms.txt",
        "巴芒大道是一座价值投资学习兼纪念站，讲解巴菲特、芒格、段永平几条可反复重读的道理，并指回可核出处。不是全文资料库，也不构成投资建议。\n\n"
        + "\n".join(urls)
        + "\n",
    )

    # sanity: no workspace paths or secrets in public tree
    forbidden = [
        "/workspace",
        "gho_",
        "ghp_",
        "sk-",
        "Grok Bot",
        "cursor.bot",
        "ayaseeri-通读/raw",
    ]
    offenders = []
    for f in DOCS.rglob("*"):
        if not f.is_file() or f.suffix in {".svg", ".woff", ".woff2", ".png"}:
            continue
        text = f.read_text(encoding="utf-8", errors="ignore")
        for token in forbidden:
            if token in text:
                offenders.append(f"{f}: {token}")
    if offenders:
        raise SystemExit("forbidden tokens in public tree:\n" + "\n".join(offenders))

    print(f"built {len(urls)} pages -> {DOCS}")


if __name__ == "__main__":
    main()
