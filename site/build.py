"""Build the static site and its versioned skill archives."""
import hashlib
import json
from functools import cache
from html import escape
from pathlib import Path
from urllib.parse import quote
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs"
REPOSITORY = "https://github.com/jiarus/llm-skill-room"
BRAND = "大模型技能小屋"
ICONS = {"video": "▷", "notes": "☷", "idea": "✧", "picture": "▧", "layout": "▤", "code": "⌘"}
CATEGORY_ORDER = ("内容创作", "办公效率", "设计视觉", "开发工具", "GitHub 同步")
CATEGORY_LABELS = {"内容创作": "写作", "办公效率": "办公", "设计视觉": "做图", "开发工具": "编程", "GitHub 同步": "开源技能"}
TRY_TASKS = {
    "meeting-notes": {
        "title": "整理会议",
        "label": "会议记录",
        "placeholder": "粘贴会议笔记或录音转写",
        "choice": "输出格式",
        "options": ("行动清单", "完整纪要"),
        "instructions": {
            "行动清单": "把下面的会议记录整理成行动清单。列出每项任务、负责人和截止时间，再单列待确认事项。原文没提到的信息标为「未明确」。",
            "完整纪要": "把下面的会议记录整理成简洁的纪要。按结论、待办和待确认事项分段。待办写明负责人和截止时间，原文没提到的信息标为「未明确」。",
        },
    },
    "article-to-video": {
        "title": "写口播",
        "label": "文章或素材",
        "placeholder": "粘贴文章，或者写下你想讲的内容",
        "choice": "视频时长",
        "options": ("60 秒", "30 秒", "90 秒"),
        "instructions": {
            duration: f"把下面的素材改成一条 {duration}的中文短视频口播。开头用一句话点出问题，正文用自然的口语讲清要点，结尾给一个具体建议。按时间段列出口播、画面和字幕，只使用素材里的事实。"
            for duration in ("60 秒", "30 秒", "90 秒")
        },
        "sample": "很多人迟迟写不出第一篇文章，因为总想一遍写完美。试试每天只写 20 分钟。计时结束就保存草稿，从里面挑一句最希望别人记住的话。第二天从这句话继续。第一篇的目标是发出来。",
    },
    "image-prompt": {
        "title": "做封面",
        "label": "封面想法",
        "placeholder": "写下主题，比如「给读书笔记做一张封面」",
        "choice": "画面比例",
        "options": ("横版 16:9", "方图 1:1", "竖版 3:4"),
        "instructions": {
            ratio: f"根据下面的想法写一条用于生成{ratio}封面的中文指令。说清主体、构图、色彩和光线，给后期添加标题留出干净的空间，不要求模型在画面生成文字。只输出一条可直接用于生图的指令。"
            for ratio in ("横版 16:9", "方图 1:1", "竖版 3:4")
        },
    },
}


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


@cache
def versioned_asset(name):
    content = (OUT / "assets" / name).read_bytes()
    version = hashlib.sha256(content).hexdigest()[:12]
    return f"assets/{name}?v={version}"


def page(title, root, content, active="", description="中文 AI 技能目录，提供技能包下载和豆包上手教程。"):
    links = (("catalog", "技能库", "catalog/"), ("guide", "豆包教程", "guide/"))
    nav = "".join(
        f'<a href="{root}{href}"' + (' aria-current="page"' if current == active else "") + f'>{label}</a>'
        for current, label, href in links
    )
    dialog = link_dialog() if active == "catalog" else ""
    try_script = f'<script defer src="{root}{versioned_asset("try.js")}"></script>' if active == "home" else ""
    return f"""<!doctype html>
<html lang="zh-CN" data-type="software">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{escape(description, quote=True)}">
<meta name="theme-color" content="#f8fafb">
<meta name="page-type" content="software">
<meta name="site-kind" content="software">
<title>{escape(title)}</title>
<link rel="stylesheet" href="{root}{versioned_asset("styles.css")}">
<link rel="icon" href="{root}assets/favicon.png" type="image/png">
<script defer src="{root}{versioned_asset("app.js")}"></script>
{try_script}
</head>
<body data-page="{active}">
<a class="skip" href="#main">跳到主要内容</a>
<header class="topbar"><div class="wrap header-inner">
<a class="brand" href="{root}"><span class="logo" aria-hidden="true"><i></i></span>{BRAND}</a>
<nav class="site-nav" aria-label="主导航">{nav}</nav>
</div></header>
<main id="main">{content}</main>
<footer class="footer"><div class="wrap footer-inner">
<span>{BRAND}</span>
<div class="footer-links"><a href="{root}trending/">热门榜</a><a href="{REPOSITORY}">源码</a></div>
</div></footer>
{dialog}
</body></html>"""


def link_dialog():
    return """<dialog id="link-dialog" aria-labelledby="link-title">
<div class="dialog-inner">
<button class="close-button" aria-label="关闭" type="button" data-close-links>×</button>
<h2 id="link-title">用链接找技能</h2>
<p>有 GitHub 链接？粘贴后就能查找或收录。</p>
<form id="link-form">
<label for="github-link">GitHub 链接</label>
<div class="link-fields">
<input type="text" id="github-link" inputmode="url" autocomplete="off" placeholder="https://github.com/作者/仓库" required>
<button class="button button-primary" type="submit">查找技能</button>
</div>
</form>
<div id="link-result" class="link-result" aria-live="polite"></div>
</div>
</dialog>"""


def card(skill):
    slug = skill["id"]
    title = escape(skill["title"])
    category = escape(skill["category"])
    label = escape(CATEGORY_LABELS.get(skill["category"], skill["category"]))
    keywords = " ".join([skill["title"], skill["summary"], skill["author"], slug, *skill["keywords"]])
    repo = escape(skill.get("repo", "").lower(), quote=True)
    download = ""
    if skill.get("archive"):
        download = f'<a class="download-link" href="../downloads/{skill["archive"]}" download aria-label="下载 {title}">下载</a>'
    else:
        download = f'<a class="download-link" href="../skills/{slug}/">查看来源</a>'
    return f"""<article class="skill-card" data-category="{category}" data-repo="{repo}" data-search="{escape(keywords, quote=True)}">
<div class="card-top">
<span class="card-category">{label}</span>
</div>
<h3><a href="../skills/{slug}/">{title}</a></h3>
<p>{escape(skill['summary'])}</p>
<div class="card-foot">
<span>{escape(skill['author'])}</span>
{download}
</div></article>"""


def try_panel(slug, task, skill, selected):
    options = "".join(
        f'<option value="{escape(task["instructions"][name], quote=True)}">{escape(name)}</option>'
        for name in task["options"]
    )
    hidden = "" if selected else " hidden"
    sample = escape(task.get("sample", skill["input"]))
    return f"""<div class="try-panel" id="try-{slug}" role="tabpanel" aria-labelledby="tab-{slug}"{hidden}>
<form class="try-form">
<div class="try-form-heading">
<label for="material-{slug}">{task["label"]}</label>
<button class="text-button" type="button" data-use-sample>填入示例</button>
</div>
<textarea id="material-{slug}" rows="4" required maxlength="16000" placeholder="{task['placeholder']}"></textarea>
<template class="try-sample">{sample}</template>
<div class="try-option">
<label for="option-{slug}">{task["choice"]}</label>
<select id="option-{slug}">{options}</select>
</div>
<div class="try-actions">
<button class="button button-primary" type="submit">复制指令</button>
<a href="https://www.doubao.com/chat/" target="_blank" rel="noopener">打开豆包</a>
</div>
<p class="try-status" aria-live="polite"></p>
<div class="try-fallback" hidden><label for="prompt-{slug}">可手动复制的指令</label>
<textarea id="prompt-{slug}" rows="4" readonly></textarea></div>
<details class="try-preview" hidden><summary>查看将复制的指令</summary><p></p></details>
</form>
<aside class="try-example">
<h3>示例结果</h3>
<p>{escape(skill['output'])}</p>
<a href="skills/{slug}/">了解并下载技能</a>
</aside>
</div>"""


def homepage(skills):
    skills_by_id = {skill["id"]: skill for skill in skills}
    tabs = []
    panels = []
    for index, (slug, task) in enumerate(TRY_TASKS.items()):
        selected = index == 0
        tabs.append(
            f'<button type="button" role="tab" id="tab-{slug}" aria-controls="try-{slug}" '
            f'aria-selected="{str(selected).lower()}" tabindex="{0 if selected else -1}">{task["title"]}</button>'
        )
        panels.append(try_panel(slug, task, skills_by_id[slug], selected))
    return f"""
<section class="wrap home-cover" aria-labelledby="home-heading">
<div class="cover-copy">
<h1 id="home-heading">把手头的事，<br><mark>交给豆包</mark>。</h1>
<p>从一段会议记录、一篇文章，<br>或一个封面想法开始。</p>
<a class="button button-primary" href="#try">选一件事试试</a>
</div>
<figure class="cover-art"><img src="assets/paper-flight.webp" width="1200" height="800" alt="" fetchpriority="high"></figure>
</section>
<section class="wrap workbench" id="try" aria-labelledby="try-heading">
<div class="workbench-heading">
<h2 id="try-heading">今天想做什么？</h2>
<p>填好素材，复制指令到豆包。</p>
</div>
<noscript><p>启动浏览器的 JavaScript 后可使用指令工具，也可直接<a href="catalog/">浏览技能库</a>。</p></noscript>
<div class="try-controls" hidden>
<div class="try-tabs" role="tablist" aria-label="选择任务">{''.join(tabs)}</div>
{''.join(panels)}
</div>
</section>
<section class="wrap library-note" aria-labelledby="library-heading">
<h2 id="library-heading">想找更多技能？</h2>
<a class="button button-outline" href="catalog/">浏览技能库</a>
</section>"""


def catalog(skills):
    filters = "".join(
        f'<button type="button" class="filter" data-filter="{category}" aria-pressed="false">{CATEGORY_LABELS[category]}</button>'
        for category in CATEGORY_ORDER if any(skill["category"] == category for skill in skills)
    )
    return f"""
<section class="catalog wrap" id="catalog" aria-labelledby="catalog-heading">
<div class="catalog-heading">
<h1 id="catalog-heading">技能库</h1>
<button class="button button-outline" type="button" data-open-links>粘贴 GitHub 链接</button>
</div>
<form id="skill-search" class="search" role="search" action="./">
<label class="sr-only" for="search-input">搜索技能</label>
<div class="search-field"><span class="search-icon" aria-hidden="true"></span>
<input id="search-input" name="q" type="search" placeholder="搜「会议纪要」或「做封面」" autocomplete="off">
<button class="button button-primary" type="submit">搜索</button></div>
</form>
<div class="filters" aria-label="按分类筛选"><button type="button" class="filter" data-filter="" aria-pressed="true">全部技能</button>{filters}</div>
<div id="repo-filter" class="repo-filter" hidden><p></p><button class="button button-outline" type="button" data-clear-repo>清除仓库筛选</button></div>
<p id="result-count" tabindex="-1" aria-live="polite">共 {len(skills)} 个技能</p>
<div class="grid" id="skill-grid">{''.join(card(skill) for skill in skills)}</div>
<div class="catalog-more"><button class="button button-outline" id="show-more" type="button" hidden>显示更多技能</button></div>
<div class="empty" id="search-empty" hidden><h3>没找到这个技能</h3><p>试试「写作」或「会议」这样的短词。</p><button class="button button-outline" type="button" data-reset>查看全部技能</button></div>
</section>"""


def detail(skill):
    root = "../../"
    slug = skill["id"]
    title = escape(skill["title"])
    try_link = f'<a class="button button-outline" href="{root}?task={slug}#try">先在豆包试用</a>' if slug in TRY_TASKS else ""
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
<a class="back" href="{root}catalog/">返回技能库</a>
<section class="detail-head">
<span class="skill-icon {skill['color']}" aria-hidden="true">{ICONS[skill['icon']]}</span>
<p class="eyebrow">{escape(skill['category'])}</p>
<h1>{title}</h1>
<p class="lede">{escape(skill['summary'])}</p>
<div class="detail-actions"><a class="button button-primary" download href="{root}downloads/{skill['archive']}">下载技能包</a>
{try_link}<a class="source-link" href="{root}guide/">豆包怎么用</a></div>
</section>
<section class="panel"><h2>使用示例</h2>
<div class="example"><div><h3>输入</h3><p>{escape(skill['input'])}</p></div>
<div><h3>示例输出</h3><p>{escape(skill['output'])}</p></div></div>
<div class="prompt-row"><p id="example-prompt">{escape(skill['prompt'])}</p><button type="button" class="button button-outline" data-copy="example-prompt">复制示例指令</button></div>
<p id="copy-status" class="sr-only" aria-live="polite"></p></section>
<details class="panel source-panel"><summary>使用条件与来源</summary><p>{escape(skill['requirements'])}</p>
<dl class="metadata"><dt>作者</dt><dd>{escape(skill['author'])}</dd>{source}</dl>
<details><summary>文件校验值</summary><code class="checksum">SHA-256 {skill['checksum']}</code></details>
</details>
</div>"""


def imported_detail(skill):
    title = escape(skill["title"])
    url = escape(skill["url"], quote=True)
    download = ""
    verification = ""
    if skill.get("archive"):
        download = f'<a class="button button-primary" download href="../../downloads/{skill["archive"]}">下载技能包</a>'
        verification = f'<details><summary>查看文件校验值</summary><code class="checksum">SHA-256 {skill["checksum"]}</code></details>'
    guide_link = '<a class="button button-outline" href="../../guide/">豆包怎么用</a>' if download else ""
    source_filter = f'../../catalog/?repo={quote(skill["repo"].lower(), safe="")}'
    reason = f'<p>{escape(skill["link_reason"])}</p>' if skill.get("link_reason") else ""
    return f"""
<div class="wrap narrow content-page">
<a class="back" href="{source_filter}">浏览同仓库技能</a>
<section class="detail-head">
<h1>{title}</h1>
<p class="lede">{escape(skill["summary"])}</p>
{reason}
<div class="detail-actions">{download}{guide_link}<a class="source-link" href="{url}">看原文</a></div>
</section>
<details class="panel source-panel">
<summary>技能来源</summary>
<dl class="metadata"><dt>来源仓库</dt><dd><a href="{url}">{escape(skill["repo"])}</a></dd>
<dt>技能名称</dt><dd><code>{escape(skill["name"])}</code></dd>
<dt>源版本</dt><dd><code>{escape(skill["commit"][:12])}</code></dd>
<dt>许可</dt><dd>{escape(skill.get("license") or "见作者原仓库")}</dd></dl>
{verification}
</details></div>"""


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
<a class="back" href="../catalog/">返回技能库</a>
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
    imported = load("data/imported.json")["skills"]
    for item in imported.values():
        skill = dict(item, category="GitHub 同步", color="teal", icon="code",
                     author=item["repo"], keywords=[item["repo"], item["name"]], imported=True)
        if skill.get("archive"):
            content = (OUT / "downloads" / skill["archive"]).read_bytes()
            skill["checksum"] = hashlib.sha256(content).hexdigest()
            skill["size"] = f"{len(content) / 1024:.1f} KB"
        skills.append(skill)
    current_archives = {skill["archive"] for skill in skills if skill.get("archive")}
    current_ids = {skill["id"] for skill in skills}
    for file in (OUT / "downloads").glob("*.zip"):
        if file.name not in current_archives:
            file.unlink()
    for file in (OUT / "skills").glob("github-*/index.html"):
        if file.parent.name not in current_ids:
            file.unlink()
            file.parent.rmdir()
    write(".nojekyll", "")
    write("index.html", page(BRAND, "./", homepage(skills), "home"))
    write("catalog/index.html", page(f"技能库 · {BRAND}", "../", catalog(skills), "catalog"))
    matches = []
    for skill in skills:
        content = imported_detail(skill) if skill.get("imported") else detail(skill)
        write(f"skills/{skill['id']}/index.html", page(f"{skill['title']} · {BRAND}", "../../", content, description=skill["summary"]))
        if "repo" in skill:
            matches.append({
                "id": skill["id"], "title": skill["title"], "repo": skill["repo"].lower(),
                "path": skill["path"], "ref": skill.get("ref", ""),
                "commit": skill["commit"], "default_branch": skill.get("default_branch", "main"),
            })
    write("skills-index.json", json.dumps(matches, ensure_ascii=False, separators=(",", ":")) + "\n")
    write("trending/index.html", page(f"GitHub 周榜 · {BRAND}", "../", trending(trend), "trending"))
    guide = (ROOT / "site" / "guide.html").read_text(encoding="utf-8")
    example_archive = next(skill["archive"] for skill in skills if skill["id"] == "article-to-video")
    guide = guide.replace("{{example_archive}}", example_archive)
    write("guide/index.html", page(f"豆包怎么用 · {BRAND}", "../", guide, "guide"))


if __name__ == "__main__":
    main()
