"""Build the static skill directory without storing downloadable archives."""
import hashlib
import json
import os
import re
from datetime import datetime
from functools import cache
from html import escape
from pathlib import Path
from urllib.parse import quote

from markdown_render import render_skill_details
from readme_metadata import readable_readme

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs"
REPOSITORY = "https://github.com/jiarus/llm-skill-room"
PUBLIC_SITE_URL = "https://jiarus.github.io/llm-skill-room/"
BRAND = "大模型技能合集"
ICONS = {"video": "▷", "notes": "☷", "idea": "✧", "picture": "▧", "layout": "▤", "code": "⌘"}
CATEGORY_ORDER = ("内容创作", "办公效率", "设计视觉", "开发工具", "GitHub 同步")
CATEGORY_LABELS = {"内容创作": "写作", "办公效率": "办公", "设计视觉": "做图", "开发工具": "编程", "GitHub 同步": "开源技能"}
WEEKLY_PICK_COUNT = 5
USE_CATEGORIES = (
    ("all", "总榜"),
    ("ppt", "PPT"),
    ("video", "视频"),
    ("writing", "文案写作"),
    ("design", "视觉设计"),
    ("coding", "编程"),
    ("assistant", "个人助理"),
    ("knowledge", "知识整理"),
    ("thinking", "思考决策"),
    ("security", "网络安全"),
    ("ecommerce", "电商"),
    ("workflow", "工作流"),
    ("other", "其他"),
)
USE_CATEGORY_LABELS = dict(USE_CATEGORIES)
USE_CATEGORY_OVERRIDES = {
    "obra/superpowers": "thinking",
    "yaosiyuuu6/odyssey-skill": "assistant",
    "alchaincyf/nuwa-skill": "assistant",
    "op7418/humanizer-zh": "writing",
    "op7418/guizang-ppt-skill": "ppt",
    "leonxlnx/taste-skill": "design",
    "anthropics/skills": "design",
    "morluto/rea": "coding",
    "mattpocock/skills": "coding",
    "affaan-m/ecc": "coding",
    "dietrichgebert/ponytail": "coding",
    "garrytan/gstack": "coding",
    "career-ops-hq/career-ops": "assistant",
    "mvanhorn/last30days-skill": "knowledge",
    "cathrynlavery/diagram-design": "design",
    "jimliu/baoyu-skills": "writing",
    "virgiliojr94/book-to-skill": "knowledge",
    "kangarooking/cangjie-skill": "knowledge",
    "googleworkspace/cli": "assistant",
    "wanshuiyin/auto-claude-code-research-in-sleep": "knowledge",
    "video-shotcraft": "video",
    "krillinai/opencreator": "video",
    "juneYaooo/rea-video": "video",
}


HOME_RECOMMENDATIONS = (
    {
        "repo": "yaosiyuuu6/odyssey-skill",
        "title": "奥德赛 Skill",
        "summary": "重大选择时，找到相似经历与参考内容",
    },
    {
        "repo": "alchaincyf/nuwa-skill",
        "title": "女娲 Skill",
        "summary": "蒸馏一个人的思维方式与表达习惯",
    },
    {
        "repo": "op7418/Humanizer-zh",
        "title": "Humanizer 中文版",
        "summary": "让中文表达更自然，减少 AI 腔",
    },
    {
        "repo": "op7418/guizang-ppt-skill",
        "title": "归藏 PPT",
        "summary": "把内容整理成适合分享和演讲的演示文稿",
    },
)
NON_TECH_REPOS = {
    "yaosiyuuu6/odyssey-skill",
    "alchaincyf/nuwa-skill",
    "op7418/humanizer-zh",
    "kangarooking/cangjie-skill",
    "jimliu/baoyu-skills",
    "op7418/guizang-ppt-skill",
    "zhayujie/cowagent",
}
WEEKLY_ZH = {
    "morluto/rea": {"title": "应用逆向分析", "audience": "开发者", "summary": "让 AI 反向分析软件运行过程，理解功能逻辑和底层行为。"},
    "mattpocock/skills": {"title": "开发技能顾问", "audience": "开发者", "summary": "帮你为当前开发任务挑选合适的技能和工作流程。"},
    "obra/superpowers": {"title": "需求与方案讨论", "audience": "想法整理", "summary": "先拆清需求、讨论方案，再开始创作或开发，减少反复修改。"},
    "affaan-m/ecc": {"title": "编程助手工具箱", "audience": "开发者", "summary": "为编程 AI 补上安全、测试、代码审查和项目记忆能力。"},
    "anthropics/skills": {"title": "网页界面设计", "audience": "设计", "summary": "帮助 AI 设计网页界面并编写前端代码，适合做网站和应用。"},
    "dietrichgebert/ponytail": {"title": "精简代码审查", "audience": "开发者", "summary": "先判断问题是否值得解决，再决定是否新增代码。"},
    "shubhamsaboo/awesome-llm-apps": {"title": "AI 应用案例集", "audience": "AI 学习", "summary": "收集 AI 应用、智能体和知识库问答的开源示例。"},
    "garrytan/gstack": {"title": "编程交付流程", "audience": "开发者", "summary": "协助编程 AI 规划、审查、测试并发布代码。"},
    "juliusbrussee/caveman": {"title": "更省话的编程助手", "audience": "开发者", "summary": "让编程 AI 回答更精简，减少重复内容、节省对话成本。"},
    "leonxlnx/taste-skill": {"title": "网页视觉设计", "audience": "设计", "summary": "为编程 AI 提供艺术指导、参考图片和浏览器验收方法。"},
    "addyosmani/agent-skills": {"title": "工程技能合集", "audience": "开发者", "summary": "面向编程 AI 的工程技能，覆盖设计、测试和代码质量。"},
    "pbakaus/impeccable": {"title": "界面设计改进", "audience": "设计", "summary": "用清楚的设计建议，帮助 AI 把界面做得更易读、耐看。"},
    "yaosiyuuu6/odyssey-skill": {"title": "奥德赛决策助手", "audience": "人生决策", "summary": "面对人生重大选择时，帮你找到相似经历和可参考的播客、视频。"},
    "alchaincyf/nuwa-skill": {"title": "女娲思维镜像", "audience": "思维整理", "summary": "借鉴名人的思考方式，帮你拆解问题、整理决策思路。"},
    "op7418/humanizer-zh": {"title": "中文表达润色", "audience": "中文写作", "summary": "让中文表达更自然，减少生硬的 AI 腔。"},
    "kangarooking/cangjie-skill": {"title": "仓颉知识整理", "audience": "知识整理", "summary": "把书籍和长视频整理成清晰、可执行的知识。"},
    "jimliu/baoyu-skills": {"title": "文章配图", "audience": "内容创作", "summary": "根据文章内容规划并生成配图与插画。"},
    "op7418/guizang-ppt-skill": {"title": "归藏 PPT", "audience": "演示文稿", "summary": "把内容整理成适合分享和演讲的演示文稿。"},
    "zhayujie/cowagent": {"title": "AI 图片创作", "audience": "视觉创作", "summary": "用文字生成或编辑图片，探索不同的视觉表达。"},
}
PROJECT_ABOUT_ZH = {
    "leonxlnx/taste-skill": (
        "Agent skills that give coding agents taste: art direction, reference images and a browser check instead of generic AI pages",
        "给编程 AI 增加设计审美：结合艺术指导、参考图片和浏览器检查，避免生成千篇一律的 AI 页面。",
    ),
}


def load(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def write(relative, content):
    target = OUT / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


@cache
def versioned_asset(name):
    content = (OUT / "assets" / name).read_bytes()
    version = hashlib.sha256(content).hexdigest()[:12]
    return f"assets/{name}?v={version}"


def chinese_summary(repo, *candidates):
    override = WEEKLY_ZH.get((repo or "").lower())
    if override:
        return override["summary"]
    usable = [" ".join(str(candidate).split()) for candidate in candidates if candidate]
    usable = [candidate for candidate in usable if candidate not in {">", ">-", "|", "|-"}]
    for candidate in usable:
        if candidate and any("\u4e00" <= char <= "\u9fff" for char in candidate):
            return candidate
    if usable:
        return usable[0]
    return "暂无中文介绍，点开详情查看原作者说明。"


def localized_title(repo, fallback):
    override = WEEKLY_ZH.get((repo or "").lower())
    return override["title"] if override else fallback


def compact_count(value):
    if value is None:
        return "待采集"
    return f"{value / 10000:.1f}万" if value >= 10000 else f"{value:,}"


def github_star_icon():
    return '<svg class="github-star" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="M8 1.2 10.1 5.5l4.7.7-3.4 3.3.8 4.7L8 12l-4.2 2.2.8-4.7-3.4-3.3 4.7-.7L8 1.2Z"/></svg>'


def upstream_zip_url(skill):
    repo = skill.get("repo", "")
    ref = skill.get("commit") or skill.get("ref") or skill.get("default_branch")
    return f"https://codeload.github.com/{repo}/zip/{quote(ref, safe='')}" if repo and ref else ""


def skill_folder_url(skill):
    repo = skill.get("repo", "")
    ref = skill.get("commit") or skill.get("ref") or skill.get("default_branch")
    if not repo or not ref:
        return skill.get("url", "")
    path = skill.get("path", "").strip("/")
    suffix = f"/{quote(path, safe='/')}" if path else ""
    return f"https://github.com/{repo}/tree/{quote(ref, safe='')}{suffix}"


def ai_copy_button(skill_url, label="安装", class_name="copy-link", success="已复制完整技能的安装说明，粘贴给 AI 即可。", folder="", path="", source_archive=""):
    assets = "".join(
        f' data-{key}="{escape(value, quote=True)}"'
        for key, value in (("skill-folder-url", folder), ("skill-path", path),
                           ("source-archive-url", source_archive)) if value
    )
    return (
        f'<button class="{escape(class_name, quote=True)}" type="button" '
        f'data-copy-skill-url="{escape(skill_url, quote=True)}" '
        f'{assets} '
        f'data-copy-success="{escape(success, quote=True)}">'
        f'{escape(label)}</button>'
    )


def skill_share_links(skill):
    github_url = skill_folder_url(skill)
    if not github_url:
        return ""
    return ai_copy_button(github_url, "复制 GitHub 地址", success="已复制完整技能的 GitHub 安装说明。",
                          folder=github_url, path=skill.get("path", ""), source_archive=upstream_zip_url(skill))


def skill_copy_button(skill, class_name="button button-primary"):
    site_url = f"{PUBLIC_SITE_URL}skills/{skill['id']}/"
    return ai_copy_button(site_url, "安装", class_name,
                          folder=skill_folder_url(skill), path=skill.get("path", ""),
                          source_archive=upstream_zip_url(skill))


def analytics_markup():
    code = os.environ.get("GOATCOUNTER_CODE", "").strip()
    if not re.fullmatch(r"[a-z0-9-]{1,63}", code):
        return "", ""
    counter_url = f"https://{code}.goatcounter.com/count"
    script = (
        f'<script data-goatcounter="{counter_url}" async '
        'src="https://gc.zgo.at/count.js"></script>'
        f'<script>fetch("https://{code}.goatcounter.com/counter/TOTAL.json")'
        '.then(response=>response.ok?response.json():Promise.reject())'
        '.then(data=>{const target=document.querySelector("#site-visit-count");if(target)target.textContent=data.count})'
        '.catch(()=>{const target=document.querySelector("#site-visit-count");if(target)target.textContent="—"});</script>'
    )
    counter = '<span class="visit-stats"><span>累计访问</span><strong id="site-visit-count" aria-live="polite">统计中</strong></span>'
    return script, counter


def page(title, root, content, active="", description="中文精选 AI 技能。复制一条带安装说明的消息，发给豆包或任意 AI 即可使用。"):
    links = (("home", "本周精选", ""), ("catalog", "技能库", "catalog/"), ("guide", "使用方法", "guide/"))
    nav = "".join(
        f'<a href="{root}{href}"' + (' aria-current="page"' if current == active else "") + f'>{label}</a>'
        for current, label, href in links
    )
    dialogs = []
    if active == "catalog":
        dialogs.append(link_dialog())
    dialog = "".join(dialogs)
    analytics_script, visit_counter = analytics_markup()
    return f"""<!doctype html>
<html lang="zh-CN" data-type="software">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=5, user-scalable=yes, viewport-fit=cover">
<meta name="description" content="{escape(description, quote=True)}">
<meta name="theme-color" content="#f8fafb">
<meta name="page-type" content="software">
<meta name="site-kind" content="software">
<title>{escape(title)}</title>
<link rel="stylesheet" href="{root}{versioned_asset("styles.css")}">
<link rel="icon" href="{root}assets/favicon.png" type="image/png">
<script defer src="{root}{versioned_asset("app.js")}"></script>
</head>
<body data-page="{active}">
<a class="skip" href="#main">跳到主要内容</a>
<header class="topbar"><div class="wrap header-inner">
<a class="brand" href="{root}"><span class="logo" aria-hidden="true"><i></i></span>{BRAND}</a>
<nav class="site-nav" aria-label="主导航">{nav}</nav>
</div></header>
<main id="main"><p id="copy-status" class="sr-only" aria-live="polite"></p>{content}</main>
<div id="copy-toast" class="copy-toast" role="status" aria-live="polite" hidden></div>
<footer class="footer"><div class="wrap footer-inner">
<span>{BRAND}</span>
<div class="footer-links">{visit_counter}<a href="{root}trending/">热门榜</a><a href="{REPOSITORY}">源码</a></div>
</div></footer>
{dialog}
{analytics_script}
</body></html>"""


def link_dialog():
    return """<dialog id="link-dialog" aria-labelledby="link-title">
<div class="dialog-inner">
<button class="close-button" aria-label="关闭" type="button" data-close-links>×</button>
<h2 id="link-title">找一个技能</h2>
<p>只收录含有 <code>SKILL.md</code> 的 GitHub 技能。</p>
<div class="dialog-tabs" role="tablist" aria-label="查找方式">
<button type="button" role="tab" id="tab-github-search" aria-selected="true" aria-controls="panel-github-search" data-dialog-tab="search">关键词搜索</button>
<button type="button" role="tab" id="tab-github-link" aria-selected="false" aria-controls="panel-github-link" data-dialog-tab="link">粘贴链接</button>
</div>
<section id="panel-github-search" role="tabpanel" aria-labelledby="tab-github-search" data-dialog-panel="search">
<form id="github-search-form">
<label for="github-search-input">技能关键词</label>
<div class="link-fields">
<input type="search" id="github-search-input" autocomplete="off" placeholder="例如：网页设计、PPT、写作" maxlength="100" required>
<button class="button button-primary" type="submit">搜索 GitHub</button>
</div>
</form>
<div id="github-search-results" class="link-result github-search-results" aria-live="polite"></div>
</section>
<section id="panel-github-link" role="tabpanel" aria-labelledby="tab-github-link" data-dialog-panel="link" hidden>
<form id="link-form">
<label for="github-link">GitHub 链接</label>
<div class="link-fields">
<input type="text" id="github-link" inputmode="url" autocomplete="off" placeholder="https://github.com/作者/仓库" required>
<button class="button button-primary" type="submit">查找技能</button>
</div>
</form>
<div id="link-result" class="link-result" aria-live="polite"></div>
<p class="sr-only" data-copy-status aria-live="polite"></p>
</section>
</div>
</dialog>"""




def card(skill):
    slug = skill["id"]
    title = escape(localized_title(skill.get("repo"), skill.get("title_zh") or skill["title"]))
    category_key = use_category(skill, skill)
    category = escape(category_key, quote=True)
    label = escape(USE_CATEGORY_LABELS.get(category_key, "其他"))
    keywords = " ".join([skill["title"], skill["summary"], skill.get("title_zh", ""), skill.get("summary_zh", ""), skill["author"], slug, *skill["keywords"]])
    repo = escape(skill.get("repo", "").lower(), quote=True)
    install_button = skill_copy_button(skill, "card-install")
    return f"""<article class="skill-card" data-category="{category}" data-repo="{repo}" data-added-at="{escape(skill.get('added_at', ''), quote=True)}" data-updated-at="{escape(skill.get('repo_updated_at', ''), quote=True)}" data-search="{escape(keywords, quote=True)}">
<div class="card-top">
<span class="card-category">{label}</span>
</div>
<h3><a href="../skills/{slug}/">{title}</a></h3>
<p>{escape(chinese_summary(skill.get('repo'), skill.get('summary_zh'), skill.get('summary')))}</p>
<div class="card-foot">
<span>{escape(skill['author'])}</span>
<div class="card-actions">{install_button}</div>
</div></article>"""


def star_chart(repo, stars=None, mode="compact"):
    chart_key = hashlib.sha1(repo.casefold().encode()).hexdigest()[:8]
    detailed = mode == "detail"
    width, height = (760, 300) if detailed else (360, 150)
    left, right = (78, 742) if detailed else (54, 350)
    baseline = height - (62 if detailed else 38)
    heading = (
        f'<header class="star-chart-head"><div><h2>星标增长趋势</h2>'
        f'<p data-period-growth>近 30 周累计新增 Star</p></div>'
        f'<p class="star-chart-current"><span>当前 Star</span><strong data-current-stars>{compact_count(stars)}</strong></p></header>'
        if detailed else ""
    )
    return f'''<div class="pick-chart{' star-chart-detail' if detailed else ''}" data-star-history="{escape(repo, quote=True)}" data-star-count="{stars if isinstance(stars, int) else ''}" data-chart-mode="{mode}">
{heading}<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(repo)} GitHub 星标增长曲线">
<defs><linearGradient id="star-area-{chart_key}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#4d9285" stop-opacity=".22"/><stop offset="100%" stop-color="#4d9285" stop-opacity="0"/></linearGradient></defs>
<path class="pick-chart-track" d="M{left} {baseline}H{right}"/>
</svg></div>'''


def skill_doc_url(skill):
    repo = skill.get("repo", "")
    if not repo:
        return ""
    ref = skill.get("commit") or skill.get("ref") or skill.get("default_branch") or "main"
    path = skill.get("path", "").strip("/")
    source_path = f"{path}/SKILL.md" if path else "SKILL.md"
    return f"https://github.com/{repo}/blob/{quote(ref, safe='')}/{quote(source_path, safe='/')}"


def project_readme_section(skill):
    """Show the author's Chinese README, or the repository's actual GitHub About."""
    repo = skill.get("repo", "")
    readme_path = skill.get("repo_readme_zh", "")
    local_path = skill.get("repo_readme_local", "")
    revision = skill.get("commit") or skill.get("default_branch") or skill.get("ref") or "main"
    project_url = f"https://github.com/{repo}"
    source_url = f"{project_url}/blob/{quote(revision, safe='')}/{quote(readme_path, safe='/')}" if readme_path else project_url
    markdown = ""
    if local_path and readme_path:
        try:
            source_file = (ROOT / local_path).resolve()
            source_file.relative_to(ROOT.resolve())
            markdown = readable_readme(source_file.read_text(encoding="utf-8"), repo, revision, readme_path)
        except (OSError, ValueError):
            pass
    if markdown:
        label = "作者提供 · 中文 README"
        heading = "项目介绍"
        body = render_skill_details(markdown)
        link_label = "查看作者原文 ↗"
    else:
        about = " ".join(str(skill.get("repo_description") or "").split())
        translated = PROJECT_ABOUT_ZH.get(repo.casefold())
        if skill.get("repo_intro_zh") and readme_path:
            label = "作者提供 · 中文 README 摘要"
            intro = skill["repo_intro_zh"]
        elif about:
            label = "GitHub About · 项目简介"
            intro = translated[1] if translated and about == translated[0] else about
        else:
            label = "项目简介"
            intro = skill.get("summary_zh") or "作者尚未填写项目简介，可查看来源仓库了解用途。"
        heading = "项目介绍"
        body = f'<p>{escape(intro)}</p>'
        link_label = "查看项目来源 ↗"
    source_link = f'<a href="{escape(source_url, quote=True)}" target="_blank" rel="noopener noreferrer">{link_label}</a>'
    return f'''<section class="panel skill-docs project-readme" aria-labelledby="project-readme-title">
<header><div><p class="eyebrow">{label}</p><h2 id="project-readme-title">{heading}</h2></div>{source_link}</header>
<div class="skill-doc-body">{body}</div>
</section>'''


def use_category(source, skill=None):
    source = source or {}
    repo = str(source.get("repo") or (skill or {}).get("repo") or "").casefold()
    override = USE_CATEGORY_OVERRIDES.get(repo)
    if override:
        return override
    # Match distinct uses from the skill name/path first. Repository descriptions
    # often mention unrelated capabilities (such as security in a coding toolkit).
    identity = " ".join(str(value or "") for value in (
        repo, source.get("title"), source.get("path"),
        (skill or {}).get("title"), (skill or {}).get("name"), (skill or {}).get("path"),
    )).casefold()
    focused = (
        ("security", ("cyber", "pentest", "penetration", "vulnerability", "bug-bounty", "bug bounty", "bughunter", "threat-hunt", "malware", "red-team", "redteam", "network-security", "网络安全", "渗透", "漏洞", "攻防", "红队", "安全审计")),
        ("ecommerce", ("ecommerce", "e-commerce", "shopify", "woocommerce", "product-listing", "social-auto-upload", "电商", "小红书", "抖店", "淘宝", "带货", "商品上架", "店铺运营")),
        ("workflow", ("workflow", "workflows", "n8n", "zapier", "make.com", "automation", "automate", "工作流", "自动化流程", "自动化工作")),
    )
    for category, terms in focused:
        if any(term in identity for term in terms):
            return category
    text = " ".join(str(value or "") for value in (
        source.get("title"), source.get("description"), source.get("path"),
        (skill or {}).get("title"), (skill or {}).get("name"), (skill or {}).get("summary"),
        (skill or {}).get("path"),
    )).casefold()
    keywords = (
        ("security", ("网络安全", "漏洞扫描", "渗透测试", "威胁情报", "bug bounty", "pentest")),
        ("ecommerce", ("电商", "店铺运营", "商品上架", "跨境电商", "shopify", "woocommerce")),
        ("workflow", ("工作流", "n8n", "zapier", "自动化流程")),
        ("ppt", ("ppt", "powerpoint", "presentation", "slides", "演示文稿", "幻灯片")),
        ("video", ("video", "film", "ffmpeg", "reel", "shorts", "视频", "剪辑", "分镜", "字幕")),
        ("writing", ("writing", "copywriting", "writer", "blog", "article", "humanizer", "postext", "文案", "写作", "文章", "润色")),
        ("design", ("design", "image", "illustration", "visual", "diagram", "figma", "poster", "图片", "插画", "视觉", "绘图", "界面")),
        ("knowledge", ("knowledge", "research", "notebooklm", "book-to", "data-analysis", "论文", "知识", "研究", "资料", "数据分析")),
        ("assistant", ("assistant", "personal", "career", "decision", "life", "memory", "cowagent", "odyssey", "nuwa", "个人", "助理", "助手", "决策", "规划", "记忆")),
        ("coding", ("code", "coding", "developer", "engineering", "software", "program", "frontend", "backend", "terminal", "security", "testing", "编程", "代码", "开发", "工程", "测试", "部署")),
    )
    for category, terms in keywords:
        if any(term in text for term in terms):
            return category
    return "other"


def available_weekly_categories(trending_data, skills):
    ranking = trending_data.get("ranking", [])
    by_repo = {}
    for skill in skills:
        if skill.get("repo"):
            by_repo.setdefault(skill["repo"].casefold(), []).append(skill)
    present = set()
    for source in ranking:
        repo = str(source.get("repo", "")).casefold()
        matches = by_repo.get(repo, [])
        skill = next((item for item in matches if item.get("path", "") == source.get("path", "")), matches[0] if matches else None)
        present.add(use_category(source, skill))
    # Keep new uses discoverable before a skill enters this week's ranking.
    categories = [(key, label) for key, label in USE_CATEGORIES
                  if key == "all" or key in present or key in {"security", "ecommerce", "workflow"}]
    return categories


def weekly_picks(trending_data, skills, kind="all"):
    ranking = trending_data.get("ranking", [])
    by_repo = {}
    for skill in skills:
        if skill.get("repo"):
            by_repo.setdefault(skill["repo"].casefold(), []).append(skill)
    items = []
    seen = set()
    for source in ranking:
        repo = str(source.get("repo", "")).casefold()
        matches = by_repo.get(repo, [])
        skill = next((item for item in matches if item.get("path", "") == source.get("path", "")), matches[0] if matches else None)
        if not repo or repo in seen:
            continue
        if kind != "all" and use_category(source, skill) != kind:
            continue
        items.append(source)
        seen.add(repo)

    rows = []
    for index, source in enumerate(items[:WEEKLY_PICK_COUNT], 1):
        repo = str(source.get("repo", "")).casefold()
        matches = by_repo.get(repo, [])
        skill = next(
            (item for item in matches if item.get("path", "") == source.get("path", "")),
            next((item for item in matches if item.get("name", "").casefold() == str(source.get("title", "")).casefold()), matches[0] if matches else None),
        )
        fallback_title = (skill.get("title_zh") or skill.get("title")) if skill else (source.get("title_zh") or source.get("title", "AI Skill"))
        title = escape(localized_title(repo, fallback_title))
        summary = escape(chinese_summary(
            repo,
            skill.get("summary_zh") if skill else None,
            skill.get("summary") if skill else None,
            source.get("summary_zh"),
            source.get("description"),
        ))
        category = USE_CATEGORY_LABELS.get(use_category(source, skill), "其他")
        stars = source.get("stars") or (skill.get("stars") if skill else None)
        metric_text = f'仓库 7 天 +{compact_count(source.get("growth", 0))} Star'
        metric = f'<span class="star-metric">{metric_text}{github_star_icon()}</span>'
        destination = f'skills/{skill["id"]}/' if skill else escape(source.get("url", "#"), quote=True)
        action = f'<a class="pick-action" href="{destination}">查看详情</a>'
        copy_action = skill_copy_button(skill, "pick-action pick-copy-ai") if skill else ai_copy_button(
            skill_folder_url(source), "安装", "pick-action pick-copy-ai",
            folder=skill_folder_url(source), path=source.get("path", ""), source_archive=upstream_zip_url(source)
        )
        chart = star_chart(source["repo"], stars)
        rows.append(
            f'''<li class="pick-row">
<span class="pick-rank" aria-hidden="true">{index:02}</span>
<div class="pick-story"><p class="pick-signal">{escape(category)} <span>·</span> {metric}</p>
<h3><a class="pick-title" href="{destination}">{title}</a></h3>
<p class="pick-summary">{summary}</p>
<p class="pick-source">{escape(source["repo"])}</p></div>
{chart}
<div class="pick-controls">{action}{copy_action}</div>
</li>'''
        )
    if not rows:
        label = USE_CATEGORY_LABELS.get(kind, "增长榜") if kind != "all" else "增长榜"
        rows.append(f'<li class="pick-empty">近 7 天暂时没有可展示的{label}技能。</li>')
    return "".join(rows)


def random_skill_data(skills):
    items = []
    for skill in skills:
        if not skill.get("id"):
            continue
        repo = skill.get("repo", "").casefold()
        info = WEEKLY_ZH.get(repo, {})
        items.append({
            "id": skill["id"],
            "title": localized_title(repo, skill.get("title_zh") or skill.get("title") or skill.get("name", "AI Skill")),
            "summary": chinese_summary(repo, skill.get("summary_zh"), skill.get("summary")),
            "category": USE_CATEGORY_LABELS.get(use_category({"repo": skill.get("repo"), "title": skill.get("title"), "description": skill.get("summary"), "path": skill.get("path")}, skill), "其他"),
        })
    payload = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    return payload.replace("<", "\\\\u003c").replace(">", "\\\\u003e").replace("&", "\\\\u0026")

def home_recommendations(skills, imported_state, featured_ids):
    by_id = {skill.get("id"): skill for skill in skills if skill.get("id")}
    by_repo = {skill.get("repo", "").casefold(): skill for skill in skills if skill.get("repo")}
    editorial = {item["repo"].casefold(): item for item in HOME_RECOMMENDATIONS}
    selected = []
    seen = set()

    def add(skill, preset=None):
        if not skill or skill.get("id") in seen:
            return
        preset = preset or {}
        summary = preset.get("summary") or chinese_summary(skill.get("repo"), skill.get("summary_zh"), skill.get("summary", ""))
        selected.append({
            "id": skill["id"],
            "title": preset.get("title") or localized_title(skill.get("repo"), skill.get("title_zh") or skill.get("title", skill.get("name", "AI Skill"))),
            "summary": summary,
        })
        seen.add(skill["id"])

    pinned_ids = {
        skill_id
        for source in imported_state.get("sources", {}).values()
        if source.get("pinned")
        for skill_id in source.get("ids", [])
    }
    for skill_id in featured_ids[:4]:
        skill = by_id.get(skill_id)
        add(skill, editorial.get(skill.get("repo", "").casefold()) if skill else None)
    if selected:
        return selected

    pinned_skills = sorted(
        (by_id[skill_id] for skill_id in pinned_ids if skill_id in by_id),
        key=lambda skill: skill.get("stars") or 0,
        reverse=True,
    )
    for skill in pinned_skills:
        add(skill, editorial.get(skill.get("repo", "").casefold()))
        if len(selected) >= 4:
            return selected

    for item in HOME_RECOMMENDATIONS:
        add(by_repo.get(item["repo"].casefold()), item)
        if len(selected) >= 4:
            break
    return selected


def github_trending_recommendations(skills, data, only_skills):
    """Preserve GitHub's weekly Trending order, linking to a local skill when available."""
    by_repo = {}
    for skill in skills:
        if skill.get("repo"):
            by_repo.setdefault(skill["repo"].casefold(), []).append(skill)
    selected = []
    for item in data.get("items", []):
        repo = str(item.get("repo") or "")
        if not repo or (only_skills and not item.get("skill_path")):
            continue
        matches = by_repo.get(repo.casefold(), [])
        folder = item.get("skill_path", "").rsplit("/", 1)[0] if "/" in item.get("skill_path", "") else ""
        skill = next((value for value in matches if value.get("path", "") == folder), matches[0] if matches else None)
        if skill:
            title = localized_title(repo, skill.get("title_zh") or skill.get("title") or skill.get("name", repo))
            summary = chinese_summary(repo, skill.get("summary_zh"), skill.get("summary"))
            destination = f'skills/{skill["id"]}/'
        else:
            title = repo.split("/", 1)[-1]
            summary = item.get("description") or repo
            source = f"https://github.com/{repo}"
            if item.get("skill_path"):
                source += f'/blob/{quote(item.get("skill_ref") or "main", safe="")}/{quote(item["skill_path"], safe="/")}'
            destination = source
        selected.append({
            "title": title, "summary": summary, "href": destination,
            "weekly_stars": item.get("weekly_stars", 0),
            "external": not bool(skill),
        })
        if len(selected) == 4:
            break
    return selected

def homepage(skills, trending_data, imported_state, featured_ids):
    updated = trending_data.get("updated", "")
    published = updated[:10].replace("-", ".") if updated else ""
    ranking = trending_data.get("ranking", [])
    has_weekly_ranking = bool(ranking)
    week_number = ""
    if updated:
        week_number = f' · 第 {datetime.strptime(updated, "%Y-%m-%d %H:%M").isocalendar().week} 周'
    if has_weekly_ranking:
        note = "仅收录含 SKILL.md 的仓库；Star 增长按整个仓库统计。"
    elif trending_data.get("has_baseline"):
        note = "这周暂无进入增长榜的技能，先看看社区近期发现。"
    else:
        note = "近 7 天数据正在积累，本周先展示社区近期发现的技能。"
    recommendations = []
    for index, item in enumerate(home_recommendations(skills, imported_state, featured_ids), 1):
        destination = f'skills/{item["id"]}/'
        recommendations.append(
            f'<li class="featured-row"><span class="featured-index">{index:02}</span>'
            f'<a class="featured-link" href="{escape(destination, quote=True)}">'
            f'<span class="featured-title">{escape(item["title"])}<span aria-hidden="true">↗</span></span>'
            f'<span class="featured-summary">{escape(item["summary"])}</span></a></li>'
        )
    feature_panel = (
        '<aside class="featured-panel" aria-labelledby="featured-heading">'
        '<div class="featured-panel-head"><h2 id="featured-heading">小屋精选</h2>'
        '<a href="catalog/">逛技能库 <span aria-hidden="true">↗</span></a></div>'
        f'<ol class="featured-list">{"".join(recommendations)}</ol></aside>'
    )
    categories = available_weekly_categories(trending_data, skills)
    tab_items = []
    panel_items = []
    for index, (key, label) in enumerate(categories):
        selected = index == 0
        selected_attr = "true" if selected else "false"
        tabindex = "" if selected else ' tabindex="-1"'
        hidden = "" if selected else " hidden"
        tab_items.append(
            f'<button id="weekly-tab-{key}" type="button" role="tab" aria-selected="{selected_attr}" '
            f'aria-controls="weekly-panel-{key}" data-weekly-tab="{key}"{tabindex}>{escape(label)}</button>'
        )
        panel_note = note if key == "all" else f"{label}技能所在仓库近 7 天 Star 增长前 5。"
        panel_items.append(
            f'<section id="weekly-panel-{key}" class="weekly-panel" role="tabpanel" '
            f'aria-labelledby="weekly-tab-{key}" data-weekly-panel="{key}" tabindex="0"{hidden}>'
            f'<p class="weekly-note">{escape(panel_note)}</p>'
            f'<ol class="pick-list">{weekly_picks(trending_data, skills, key)}</ol></section>'
        )
    category_tabs = "".join(tab_items)
    category_panels = "".join(panel_items)
    return f"""
<div class="wrap home-edition">
<section class="edition-intro" aria-labelledby="home-heading">
<div class="edition-copy">
<p class="edition-label">本周技能手记{week_number} <span>{published}</span></p>
<h1 id="home-heading">实时更新<br>GitHub 热门技能</h1>
<p>看增长最快的技能，也看看适合自己的。中文简介、项目来源，都在这里。</p>
<a class="edition-guide" href="guide/"><span class="edition-guide-title">怎么使用 <span aria-hidden="true">↗</span></span><small>复制地址，发给豆包或其他 AI</small></a>
</div>
<div class="edition-visual">
<figure class="edition-art" aria-hidden="true"><img src="assets/paper-flight.webp" width="1200" height="800" alt="" fetchpriority="high"></figure>
{feature_panel}
</div>
</section>
<section class="weekly-section" aria-labelledby="weekly-heading">
<header class="weekly-heading">
<div><p class="eyebrow">含技能仓库 · Star 增长</p><h2 id="weekly-heading">近 7 天热门技能</h2></div>
<div class="weekly-tools"><a href="trending/">查看近 7 天热榜</a></div>
</header>
<div class="weekly-tabs" role="tablist" aria-label="按技能用途筛选">{category_tabs}</div>
{category_panels}

</section>
<nav class="home-continue" aria-label="继续浏览">
<a href="catalog/"><span>按用途找技能</span><small>浏览写作、办公、做图等技能</small></a>
<a href="catalog/?import=1"><span>我有一个技能链接</span><small>已收录可查看来源，未收录可申请同步</small></a>
</nav>
</div>"""


def catalog(skills):
    present = {use_category(skill, skill) for skill in skills} | {"security", "ecommerce", "workflow"}
    filters = "".join(
        f'<button type="button" class="filter" data-filter="{key}" aria-pressed="false">{escape(label)}</button>'
        for key, label in USE_CATEGORIES
        if key != "all" and key in present
    )
    return f"""
<section class="catalog wrap" id="catalog" aria-labelledby="catalog-heading">
<div class="catalog-heading">
<div><p class="eyebrow">按用途浏览</p><h1 id="catalog-heading">技能库</h1></div>
<div class="catalog-actions">
<a class="button button-outline catalog-search-entry" href="#search-input">
<svg viewBox="0 0 20 20" aria-hidden="true" focusable="false"><circle cx="8.7" cy="8.7" r="5.5"></circle><path d="m13 13 4 4"></path></svg><span>搜索技能</span>
</a>
<button class="button button-outline" type="button" data-open-links>添加技能</button>
</div>
</div>
<form id="skill-search" class="search" role="search" action="./">
<label class="sr-only" for="search-input">搜索技能</label>
<div class="search-field"><span class="search-icon" aria-hidden="true"></span>
<input id="search-input" name="q" type="search" placeholder="搜「会议纪要」或「做封面」" autocomplete="off">
<button class="button button-primary" type="submit">搜索</button></div>
</form>
<section class="catalog-discovery" aria-label="随机发现技能">
<p class="eyebrow">灵感发现</p>
<button class="random-button" type="button" data-random-pick>手气不错 <span aria-hidden="true">✳</span></button>
</section>
<section id="random-results" class="random-results catalog-random-results" aria-label="随机推荐的技能" aria-live="polite" hidden>
<ul data-random-list></ul>
</section>
<script id="random-skill-data" type="application/json">{random_skill_data(skills)}</script>
<p class="eyebrow catalog-use-label">按用途分类</p>
<div class="filters" role="group" aria-label="按技能用途筛选"><button type="button" class="filter" data-filter="" aria-pressed="true">全部技能</button>{filters}</div>
<div id="repo-filter" class="repo-filter" hidden><p></p><button class="button button-outline" type="button" data-clear-repo>清除仓库筛选</button></div>
<div class="catalog-list-tools"><p id="result-count" tabindex="-1" aria-live="polite">共 {len(skills)} 个技能</p>
<label class="catalog-sort-label" for="catalog-sort">排序 <select id="catalog-sort" aria-label="技能排序"><option value="default">默认排序</option><option value="newest">最新收录</option><option value="updated">最近更新</option></select></label></div>
<div class="grid" id="skill-grid">{''.join(card(skill) for skill in skills)}</div>
<div class="catalog-more"><button class="button button-outline" id="show-more" type="button" hidden>显示更多技能</button></div>
<div class="empty" id="search-empty" hidden><h3>没找到这个技能</h3><p>可以搜索 GitHub 上的技能，也可以浏览全部技能。</p><div class="empty-actions"><button class="button button-primary" type="button" data-open-links>搜索 GitHub 技能</button><button class="button button-outline" type="button" data-reset>查看全部技能</button></div></div>
</section>"""


def detail(skill):
    root = "../../"
    slug = skill["id"]
    title = escape(localized_title(skill.get("repo"), skill.get("title_zh") or skill["title"]))
    summary = escape(chinese_summary(skill.get("repo"), skill.get("summary_zh"), skill.get("summary")))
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
    chart = star_chart(skill["repo"], skill.get("stars"), "detail") if skill.get("repo") else ""
    return f"""
<div class="wrap narrow content-page">
<a class="back" href="{root}catalog/">返回技能库</a>
<section class="detail-head">
<span class="skill-icon {skill['color']}" aria-hidden="true">{ICONS[skill['icon']]}</span>
<p class="eyebrow">{escape(skill['category'])}</p>
<h1>{title}</h1>
<p class="lede">{summary}</p>
<div class="detail-actions">{skill_copy_button(skill)}
{f'<a class="button button-outline" href="{escape(upstream_zip_url(skill), quote=True)}" target="_blank" rel="noopener noreferrer">下载原仓库 ZIP</a>' if upstream_zip_url(skill) else ''}
{skill_share_links(skill)}</div>
</section>
{f'<section class="panel detail-trend">{chart}</section>' if chart else ''}
{project_readme_section(skill) if skill.get('repo') else ''}
<section class="panel"><h2>使用示例</h2>
<div class="example"><div><h3>输入</h3><p>{escape(skill['input'])}</p></div>
<div><h3>示例输出</h3><p>{escape(skill['output'])}</p></div></div>
<div class="prompt-row"><p id="example-prompt">{escape(skill['prompt'])}</p><button type="button" class="button button-outline" data-copy="example-prompt">复制示例指令</button></div>
</section>
<details class="panel source-panel"><summary>使用条件与来源</summary><p>{escape(skill['requirements'])}</p>
<dl class="metadata"><dt>作者</dt><dd>{escape(skill['author'])}</dd>{source}</dl>
</details>
</div>"""


def imported_detail(skill, siblings=()):
    title = escape(localized_title(skill.get("repo"), skill.get("title_zh") or skill["title"]))
    summary = escape(chinese_summary(skill.get("repo"), skill.get("summary_zh"), skill.get("summary")))
    url = escape(skill["url"], quote=True)
    download = f'<a class="button button-outline" href="{escape(upstream_zip_url(skill), quote=True)}" target="_blank" rel="noopener noreferrer">下载原仓库 ZIP</a>' if upstream_zip_url(skill) else ""
    share_links = skill_share_links(skill)
    source_filter = f'../../catalog/?repo={quote(skill["repo"].lower(), safe="")}'
    reason = '<p>请保留技能目录中的全部脚本、资料和素材。</p>'
    chart = star_chart(skill["repo"], skill.get("stars"), "detail")
    others = sorted((item for item in siblings if item["id"] != skill["id"]), key=lambda item: item["name"].casefold())
    related = ""
    if others:
        links = "".join(
            f'<li><a href="../{escape(item["id"], quote=True)}/">'
            f'{escape(localized_title(item.get("repo"), item.get("title_zh") or item["title"]))}</a></li>'
            for item in others
        )
        related = (f'<details class="panel related-skills"><summary>同仓库的其他技能 <span>{len(others)} 个</span></summary>'
                   f'<ul>{links}</ul></details>')
    return f"""
<div class="wrap narrow content-page">
<a class="back" href="{source_filter}">浏览同仓库技能</a>
<section class="detail-head">
<h1>{title}</h1>
<p class="lede">{summary}</p>
{reason}
<div class="detail-actions">{skill_copy_button(skill)}{download}{share_links}</div>

</section>
<section class="panel detail-trend">{chart}</section>
{project_readme_section(skill)}
{related}
<details class="panel source-panel" id="skill-source">
<summary>技能来源</summary>
<dl class="metadata"><dt>来源仓库</dt><dd><a href="{url}">{escape(skill["repo"])}</a></dd>
<dt>技能名称</dt><dd><code>{escape(skill["name"])}</code></dd>
{f'<dt>完整仓库</dt><dd><a href="{escape(upstream_zip_url(skill), quote=True)}" target="_blank" rel="noopener noreferrer">下载作者 ZIP ↗</a></dd>' if upstream_zip_url(skill) else ""}
{f'<dt>GitHub About</dt><dd>{escape(skill["repo_description"])}</dd>' if skill.get("repo_intro_zh") and skill.get("repo_description") else ""}
{f'<dt>源版本</dt><dd><code>{escape(skill["commit"][:12])}</code></dd>' if skill.get("commit") else ""}
<dt>许可</dt><dd>{escape(skill.get("license") or "见作者原仓库")}</dd></dl>
</details></div>"""


def trend_row(item, rank=None):
    title = escape(localized_title(item["repo"], item.get("title_zh") or item["title"]))
    repo = escape(item["repo"])
    source_url = escape(item["url"], quote=True)
    change = f'<span class="growth">+{compact_count(item["growth"])} <span>仓库近 7 天 Star</span>{github_star_icon()}</span>' if rank else ""
    rank_html = f'<span class="rank">{rank:02}</span>' if rank else '<span class="skill-icon blue" aria-hidden="true">⌘</span>'
    desc = escape(chinese_summary(item["repo"], item.get("summary_zh"), item.get("description")))
    stars = f"仓库 {compact_count(item.get('stars'))} Star {github_star_icon()}"
    send_button = ai_copy_button(skill_folder_url(item), "安装", "trend-copy-ai",
                                 folder=skill_folder_url(item), path=item.get("path", ""), source_archive=upstream_zip_url(item))
    return f"""<li class="trend-item">{rank_html}<div class="trend-body">
<a href="{source_url}">{title}</a><span>{repo}</span><p>{desc}</p>{send_button}</div>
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
    candidate_copy = ("当前按 GitHub 收藏数展示。点击名称可查看技能来源。"
                      if data["updated"] else "点击名称可查看 GitHub 上的原始技能目录。")
    discovery = f'<section class="trend-section"><h2>近期收录</h2><p class="muted">{candidate_copy}</p><ul class="trend-list">{candidate_rows}</ul></section>' if candidates else ""
    return f"""<div class="wrap narrow content-page">
<a class="back" href="../catalog/">返回技能库</a>
<section class="detail-head trend-head">
<p class="eyebrow"><span></span> GitHub</p><h1>含技能仓库增长榜</h1>
<p class="lede">只展示能找到 SKILL.md 的公开仓库。按整个仓库近 7 天新增的 Star 排序，仓库热度不代表单个技能的使用量。</p>{updated}
</section>
<section class="trend-section"><h2>近 7 天热度</h2>{weekly}</section>
{discovery}
</div>"""


def catalog_skills(trend, imported_state, featured_ids=()):
    """Build the public library from the current top 100 plus pinned imports."""
    imported = imported_state.get("skills", {})
    by_source = {
        (item["repo"].casefold(), item.get("path", "")): item
        for item in imported.values()
    }
    skills = []
    included_ids = set()
    for source in trend.get("candidates", [])[:100]:
        repo = source["repo"]
        path = source.get("path", "")
        item = by_source.get((repo.casefold(), path))
        if item:
            skill = dict(item)
        else:
            name = source.get("name") or source.get("title", "skill").lower().replace(" ", "-")
            digest = hashlib.sha256(f"{repo.casefold()}/{path}".encode()).hexdigest()[:10]
            skill = {
                "id": f"github-{name}-{digest}",
                "name": name,
                "title": source.get("title") or name.replace("-", " ").title(),
                "summary": source.get("description", ""),
                "repo": repo,
                "path": path,
                "ref": source.get("ref", "main"),
                "commit": source.get("commit", ""),
                "license": source.get("license", ""),
                "url": source["url"],
                "default_branch": source.get("ref", "main"),
            }
        skill.update(
            category="GitHub 同步", color="teal", icon="code",
            author=skill["repo"], keywords=[skill["repo"], skill["name"], "GitHub", "Agent Skills"],
            imported=True,
        )
        skill["title_zh"] = source.get("title_zh") or skill.get("title_zh") or ""
        skill["summary_zh"] = source.get("summary_zh") or skill.get("summary_zh") or ""
        for field in ("details", "details_path", "details_zh"):
            if source.get(field):
                skill[field] = source[field]
        skill["stars"] = source.get("stars")
        skill["repo_updated_at"] = source.get("repo_updated_at") or skill.get("repo_updated_at", "")
        skill["repo_description"] = source.get("repo_description") or skill.get("repo_description", "")
        skill["repo_intro_zh"] = source.get("repo_intro_zh") or skill.get("repo_intro_zh", "")
        skill["repo_readme_zh"] = source.get("repo_readme_zh") or skill.get("repo_readme_zh", "")
        skill["repo_readme_local"] = source.get("repo_readme_local") or skill.get("repo_readme_local", "")
        skills.append(skill)
        included_ids.add(skill["id"])

    repo_info = {item.get("repo", "").casefold(): item for item in trend.get("candidates", [])}
    pinned_ids = {
        skill_id
        for source in imported_state.get("sources", {}).values()
        if source.get("pinned")
        for skill_id in source.get("ids", [])
    }
    pinned_ids.update(featured_ids)
    for item in imported.values():
        if item["id"] in included_ids or item["id"] not in pinned_ids:
            continue
        skill = dict(item, category="GitHub 同步", color="teal", icon="code",
                     author=item["repo"], keywords=[item["repo"], item["name"], "GitHub", "Agent Skills"], imported=True)
        source = repo_info.get(item["repo"].casefold(), {})
        for field in ("repo_description", "repo_intro_zh", "repo_readme_zh", "repo_readme_local"):
            skill[field] = source.get(field) or skill.get(field, "")
        skills.append(skill)
        included_ids.add(skill["id"])
    return skills


def main():
    trend = load("data/trending.json")
    imported_state = load("data/imported.json")
    featured_ids = load("data/featured.json").get("ids", [])
    skills = catalog_skills(trend, imported_state, featured_ids)
    for skill in skills:
        skill.pop("archive", None)
        skill.pop("checksum", None)
        skill.pop("size", None)
    current_ids = {skill["id"] for skill in skills}
    for file in (OUT / "downloads").glob("*.zip"):
        file.unlink()
    for file in (OUT / "skills").glob("*/index.html"):
        if file.parent.name not in current_ids:
            file.unlink()
            try:
                file.parent.rmdir()
            except OSError:
                pass
    write(".nojekyll", "")
    write("index.html", page(BRAND, "./", homepage(skills, trend, imported_state, featured_ids), "home"))
    write("catalog/index.html", page(f"技能库 · {BRAND}", "../", catalog(skills), "catalog"))
    matches = []
    by_repo = {}
    for skill in skills:
        if skill.get("repo"):
            by_repo.setdefault(skill["repo"].casefold(), []).append(skill)
    for skill in skills:
        content = imported_detail(skill, by_repo.get(skill.get("repo", "").casefold(), [])) if skill.get("imported") else detail(skill)
        page_title = localized_title(skill.get("repo"), skill.get("title_zh") or skill.get("title") or skill.get("name", "AI Skill"))
        page_summary = chinese_summary(skill.get("repo"), skill.get("summary_zh"), skill.get("summary", ""))
        write(f"skills/{skill['id']}/index.html", page(f"{page_title} · {BRAND}", "../../", content, description=page_summary))
        if "repo" in skill:
            matches.append({
                "id": skill["id"], "title": skill["title"], "repo": skill["repo"].lower(),
                "path": skill["path"], "ref": skill.get("ref", ""),
                "commit": skill["commit"], "default_branch": skill.get("default_branch", "main"),
            })
    write("skills-index.json", json.dumps(matches, ensure_ascii=False, separators=(",", ":")) + "\n")
    write("trending/index.html", page(f"GitHub 周榜 · {BRAND}", "../", trending(trend), "trending"))
    guide = (ROOT / "site" / "guide.html").read_text(encoding="utf-8")
    write("guide/index.html", page(f"使用方法 · {BRAND}", "../", guide, "guide"))


if __name__ == "__main__":
    main()

