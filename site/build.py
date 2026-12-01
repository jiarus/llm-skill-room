"""Build the static site and its versioned skill archives."""
import hashlib
import json
from html import escape
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs"
REPOSITORY = "https://github.com/jiarus/llm-skill-room"
BRAND = "大模型技能小屋"
ICONS = {"video": "▷", "notes": "☷", "idea": "✧", "picture": "▧", "layout": "▤", "code": "⌘"}
CATEGORY_ORDER = ("内容创作", "办公效率", "设计视觉", "开发工具")


def load(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def write(relative, content):
    target = OUT / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def package(skill):
    slug = skill["id"]
    folder = ROOT / "skills" / slug
    if not (folder / "SKILL.md").is_file():
        raise ValueError(f"Missing SKILL.md for {slug}")
    version = skill.get("commit", "1.0.0")[:12]
    target = OUT / "downloads" / f"{slug}-{version}.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(target, "w") as archive:
        for file in sorted(folder.rglob("*")):
            if file.is_symlink() or not file.is_file():
                continue
            entry = ZipInfo(f"{slug}/{file.relative_to(folder).as_posix()}")
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, file.read_bytes(), compress_type=ZIP_DEFLATED)
    data = target.read_bytes()
    skill["archive"] = target.name
    skill["size"] = f"{len(data) / 1024:.1f} KB"
    skill["checksum"] = hashlib.sha256(data).hexdigest()


def page(title, root, content, active="", description="中文 AI 技能目录与 GitHub 周榜，支持直接下载技能包。"):
    links = (("skills", "技能目录", ""), ("trending", "GitHub 周榜", "trending/"), ("guide", "安装指南", "guide/"))
    nav = "".join(
        f'<a href="{root}{href}"' + (' aria-current="page"' if current == active else "") + f'>{label}</a>'
        for current, label, href in links
    )
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{escape(description, quote=True)}">
<meta name="theme-color" content="#f7f8fc">
<title>{escape(title)}</title>
<link rel="stylesheet" href="{root}assets/styles.css">
<link rel="icon" href="{root}assets/favicon.png" type="image/png">
<script defer src="{root}assets/app.js"></script>
</head>
<body>
<a class="skip" href="#main">跳到主要内容</a>
<header class="topbar"><div class="wrap header-inner">
<a class="brand" href="{root}"><span class="logo" aria-hidden="true"><i></i></span>{BRAND}</a>
<nav class="site-nav" aria-label="主导航">{nav}</nav>
<button class="button button-outline link-launch" type="button" data-open-links><span aria-hidden="true">⌘</span> GitHub 链接</button>
</div></header>
<main id="main">{content}</main>
<footer class="footer"><div class="wrap footer-inner">
<a class="brand" href="{root}"><span class="logo" aria-hidden="true"><i></i></span>{BRAND}</a>
<a href="{REPOSITORY}">查看项目源码</a>
</div></footer>
<dialog id="link-dialog" aria-labelledby="link-title">
<div class="dialog-inner">
<button class="close-button" aria-label="关闭" type="button" data-close-links>×</button>
<h2 id="link-title">查找 GitHub 技能</h2>
<p>粘贴 GitHub 仓库或技能目录的链接，查找本站已有的下载包。</p>
<form id="link-form">
<label class="sr-only" for="github-link">GitHub 链接</label>
<input type="text" id="github-link" inputmode="url" autocomplete="off" placeholder="https://github.com/作者/仓库" required>
<button class="button button-primary" type="submit">查找技能</button>
</form>
<div id="link-result" class="link-result" aria-live="polite"></div>
</div>
</dialog>
</body></html>"""


def card(skill):
    slug = skill["id"]
    title = escape(skill["title"])
    label = escape(skill["category"])
    keywords = " ".join([skill["title"], skill["summary"], skill["author"], slug, *skill["keywords"]])
    upstream = ""
    if "repo" in skill:
        upstream = f' data-repo="{skill["repo"]}" data-source-path="{skill["path"]}"'
    return f"""<article class="skill-card" data-category="{label}" data-search="{escape(keywords, quote=True)}">
<div class="card-top">
<span class="skill-icon {skill['color']}" aria-hidden="true">{ICONS[skill['icon']]}</span>
<span class="card-category">{label}</span>
</div>
<h3><a href="skills/{slug}/"{upstream}>{title}</a></h3>
<p>{escape(skill['summary'])}</p>
<div class="card-foot">
<span>{escape(skill['author'])}</span>
<a class="download-link" href="downloads/{skill['archive']}" download aria-label="下载 {title}"><span aria-hidden="true">↓</span> 下载 ZIP</a>
</div></article>"""


def homepage(skills, trend):
    filters = "".join(
        f'<button type="button" class="filter" data-filter="{category}" aria-pressed="false">{category}</button>'
        for category in CATEGORY_ORDER if any(skill["category"] == category for skill in skills)
    )
    trend_copy = ("按近 7 天新增 Star 浏览 GitHub 上值得关注的技能。"
                  if trend["ranking"] else "浏览自动收录的 GitHub 技能，查看近 7 天热度的采集进度。")
    return f"""
<section class="wrap hero">
<div class="hero-copy">
<p class="eyebrow"><span></span> AI 技能库</p>
<h1>你想让 AI<br><em>帮你做什么？</em></h1>
<p class="hero-description">用中文找到合适的技能，下载后导入你常用的 AI 工具。从口播脚本到会议纪要，每份技能都有示例。</p>
<form id="skill-search" class="search" role="search" action="#catalog">
<label for="search-input" class="sr-only">搜索技能</label><span class="search-icon" aria-hidden="true"></span>
<input id="search-input" type="search" placeholder="试试「口播脚本」或「做封面」" autocomplete="off">
<button class="button button-primary" type="submit">搜索</button>
</form>
<div class="suggestions"><span>常用搜索</span>
<button type="button" data-query="口播脚本">口播脚本</button>
<button type="button" data-query="会议纪要">会议纪要</button>
<button type="button" data-query="生图提示词">生图提示词</button>
</div>
</div>
<div class="hero-art"><img src="assets/skill-house.webp" width="960" height="720" alt="" fetchpriority="high"></div>
</section>
<section class="catalog wrap" id="catalog" aria-labelledby="catalog-heading">
<div class="section-heading"><h2 id="catalog-heading" tabindex="-1">浏览技能</h2><p id="result-count" aria-live="polite">共 {len(skills)} 个技能</p></div>
<div class="filters" aria-label="按分类筛选"><button type="button" class="filter" data-filter="" aria-pressed="true">全部技能</button>{filters}</div>
<div class="grid" id="skill-grid">{''.join(card(skill) for skill in skills)}</div>
<div class="empty" id="search-empty" hidden><h3>没有找到匹配的技能</h3><p>试试更短的关键词，或者换一个分类。</p><button class="button button-outline" type="button" data-reset>查看全部技能</button></div>
</section>
<section class="wrap handrail">
<div><h2>GitHub 技能周榜</h2><p>{trend_copy}</p></div>
<a class="button button-primary" href="trending/">查看周榜</a>
</section>"""


def detail(skill):
    root = "../../"
    slug = skill["id"]
    title = escape(skill["title"])
    source = ""
    if "repo" in skill:
        url = f"https://github.com/{skill['repo']}/tree/{skill['commit']}/{skill['path']}"
        source = (
            f'<dt>许可证</dt><dd>{escape(skill["license"])}</dd>'
            f'<dt>源版本</dt><dd><code>{skill["commit"][:12]}</code></dd>'
            f'<dt>GitHub 来源</dt><dd><a href="{url}">{escape(skill["repo"])}</a></dd>'
        )
    else:
        source = "<dt>版本</dt><dd>1.0.0</dd>"
    return f"""
<div class="wrap narrow content-page">
<a class="back" href="{root}#catalog">返回技能目录</a>
<section class="detail-head">
<span class="skill-icon {skill['color']}" aria-hidden="true">{ICONS[skill['icon']]}</span>
<p class="eyebrow">{escape(skill['category'])}</p>
<h1>{title}</h1>
<p class="lede">{escape(skill['summary'])}</p>
<div class="detail-actions"><a class="button button-primary" download href="{root}downloads/{skill['archive']}"><span aria-hidden="true">↓</span> 下载技能包 <small>{skill['size']}</small></a>
<a class="button button-outline" href="{root}guide/">查看安装指南</a></div>
</section>
<section class="panel"><h2>使用示例</h2>
<div class="example"><div><h3>输入</h3><p>{escape(skill['input'])}</p></div>
<div><h3>示例输出</h3><p>{escape(skill['output'])}</p></div></div>
<div class="prompt-row"><p id="example-prompt">{escape(skill['prompt'])}</p><button type="button" class="button button-outline" data-copy="example-prompt">复制示例指令</button></div>
<p id="copy-status" class="sr-only" aria-live="polite"></p></section>
<section class="panel"><h2>使用前准备</h2><p>{escape(skill['requirements'])}</p>
<dl class="metadata"><dt>作者</dt><dd>{escape(skill['author'])}</dd>{source}</dl>
<details><summary>查看文件校验值</summary><code class="checksum">SHA-256 {skill['checksum']}</code></details>
</section>
</div>"""


def trend_row(item, rank=None):
    title = escape(item["title"])
    repo = escape(item["repo"])
    source_url = escape(item["url"], quote=True)
    change = f'<span class="growth">+{item["growth"]:,} <span>近 7 天</span></span>' if rank else ""
    rank_html = f'<span class="rank">{rank:02}</span>' if rank else '<span class="skill-icon blue" aria-hidden="true">⌘</span>'
    desc = escape(item.get("description") or "查看仓库中的技能说明。")
    stars = f"{item['stars']:,} 总 Star" if item["stars"] is not None else "待采集"
    return f"""<li class="trend-item">{rank_html}<div class="trend-body">
<a href="{source_url}">{title}</a><span>{repo}</span><p>{desc}</p></div>
<div class="trend-stars">{change}<small>{stars}</small></div></li>"""


def trending(data):
    ranking, candidates = data["ranking"], data["candidates"]
    updated = f'<p class="muted">上次采集：{escape(data["updated"])}（北京时间）</p>' if data["updated"] else ""
    if ranking:
        rows = "".join(trend_row(item, index) for index, item in enumerate(ranking, 1))
        weekly = f'<ol class="trend-list">{rows}</ol>'
    elif data.get("has_baseline"):
        weekly = '<div class="empty"><h3>暂无可排名的技能</h3><p>本期尚未发现采样完整且净增为正的仓库。可以继续浏览近期收录。</p></div>'
    else:
        weekly = '<div class="empty"><h3>正在累计 7 天数据</h3><p>每天记录一次 GitHub Star 数。积累满 7 天后，这里会显示净增榜单。</p></div>'
    candidate_rows = "".join(trend_row(item) for item in candidates)
    candidate_copy = ("当前按总 Star 展示。点击名称可查看 GitHub 上的原始技能目录。"
                      if data["updated"] else "点击名称可查看 GitHub 上的原始技能目录。")
    discovery = f'<section class="trend-section"><h2>近期收录</h2><p class="muted">{candidate_copy}</p><ul class="trend-list">{candidate_rows}</ul></section>' if candidates else ""
    return f"""<div class="wrap narrow content-page">
<a class="back" href="../">返回技能目录</a>
<section class="detail-head trend-head">
<p class="eyebrow"><span></span> GitHub</p><h1>技能周榜</h1>
<p class="lede">每天发现包含 Agent Skills 的公开仓库。榜单按来源仓库近 7 天的净增 Star 排序，每个仓库展示一个技能。</p>{updated}
</section>
<section class="trend-section"><h2>近 7 天热度</h2>{weekly}</section>
{discovery}
</div>"""


def main():
    skills = load("site/catalog.json")
    trend = load("data/trending.json")
    for skill in skills:
        package(skill)
    current_archives = {skill["archive"] for skill in skills}
    for file in (OUT / "downloads").glob("*.zip"):
        if file.name not in current_archives:
            file.unlink()
    write(".nojekyll", "")
    write("index.html", page(BRAND, "./", homepage(skills, trend), "skills"))
    for skill in skills:
        write(f"skills/{skill['id']}/index.html", page(f"{skill['title']} · {BRAND}", "../../", detail(skill), description=skill["summary"]))
    write("trending/index.html", page(f"GitHub 周榜 · {BRAND}", "../", trending(trend), "trending"))
    guide = (ROOT / "site" / "guide.html").read_text(encoding="utf-8")
    write("guide/index.html", page(f"安装指南 · {BRAND}", "../", guide, "guide"))


if __name__ == "__main__":
    main()
