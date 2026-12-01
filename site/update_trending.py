"""Discover public Agent Skills and compute rolling 7-day net Star growth."""
import json
import os
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
QUERIES = (
    ("topic:agent-skills stars:>=10 archived:false fork:false", "stars"),
    ("topic:agent-skills stars:>=10 archived:false fork:false", "updated"),
    ("topic:claude-skills stars:>=10 archived:false fork:false", "updated"),
    ("agent skills in:name,description stars:>=30 archived:false fork:false", "stars"),
)
PREFERRED = {
    "anthropics/skills": "skills/frontend-design/SKILL.md",
    "obra/superpowers": "skills/brainstorming/SKILL.md",
    "vercel-labs/skills": "skills/find-skills/SKILL.md",
}
REPO_NAME = re.compile(r"[\w.-]+/[\w.-]+", re.ASCII)
SKILL_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def github(path, **query):
    params = "?" + urlencode(query) if query else ""
    request = Request(
        f"https://api.github.com{path}{params}",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "User-Agent": "llm-skill-room-weekly",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    for attempt in range(3):
        try:
            with urlopen(request, timeout=22) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise
        except (TimeoutError, URLError):
            if attempt == 2:
                raise
        time.sleep(2 ** (attempt + 1))


def read(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def save(relative, value):
    target = ROOT / relative
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)


def cache_star_charts(items):
    """Cache the public Star History SVGs locally so the site has no chart CDN dependency."""
    target = ROOT / "docs" / "assets" / "star-history"
    target.mkdir(parents=True, exist_ok=True)
    keep = set()
    for item in items:
        repo = item["repo"]
        filename = repo.replace("/", "--").casefold() + ".svg"
        keep.add(filename)
        request = Request(
            "https://api.star-history.com/svg?" + urlencode({"repos": repo, "type": "Date"}),
            headers={"User-Agent": "llm-skill-room-weekly", "Accept": "image/svg+xml"},
        )
        try:
            with urlopen(request, timeout=20) as response:
                chart = response.read(1_500_000)
            if b"<svg" not in chart[:2048]:
                print(f"Star History did not return SVG for {repo}")
                continue
            (target / filename).write_bytes(chart)
        except (HTTPError, URLError, TimeoutError, OSError) as error:
            print(f"Could not cache Star History chart for {repo}: {error}")

    for old_chart in target.glob("*.svg"):
        if old_chart.name not in keep:
            old_chart.unlink()


def skill_files(tree):
    if tree.get("truncated"):
        print("GitHub returned a partial tree")
    return [
        entry["path"] for entry in tree["tree"]
        if entry["type"] == "blob" and entry["mode"] == "100644"
        and entry["path"].split("/")[-1] == "SKILL.md"
    ]


def candidate(repo):
    name = repo["full_name"]
    branch = repo["default_branch"]
    tree = github(f"/repos/{name}/git/trees/{quote(branch, safe='')}", recursive=1)
    paths = skill_files(tree)
    if not paths:
        return None

    selected = PREFERRED.get(name)
    if selected not in paths:
        selected = min(paths, key=lambda path: (path != "SKILL.md", not path.startswith("skills/"), path.count("/"), path.casefold()))
    folder = selected.rsplit("/", 1)[0] if "/" in selected else ""
    skill_name = folder.rsplit("/", 1)[-1] if folder else repo["name"]
    if not SKILL_NAME.fullmatch(skill_name):
        skill_name = repo["name"]
    destination = "tree" if folder else "blob"
    source = folder or selected
    return {
        "repo": name,
        "title": skill_name[:100],
        "description": (repo.get("description") or "")[:165],
        "url": f"https://github.com/{name}/{destination}/{quote(branch, safe='')}/{quote(source)}",
        "stars": repo["stargazers_count"],
    }


def discover(last_snapshot):
    repositories = {}
    for term, sort in QUERIES:
        response = github("/search/repositories", q=term, sort=sort, per_page=16)
        for repo in response["items"]:
            if REPO_NAME.fullmatch(repo["full_name"]):
                repositories.setdefault(repo["full_name"], repo)

    # Keep measuring yesterday's candidates even if they slide down search results.
    for name in dict.fromkeys([*PREFERRED, *list(last_snapshot)[:20]]):
        if not REPO_NAME.fullmatch(name) or name in repositories:
            continue
        try:
            repo = github(f"/repos/{name}")
        except HTTPError as error:
            if error.code == 404:
                continue
            raise
        if not repo.get("archived") and not repo.get("private"):
            repositories[name] = repo
    preferred = [repositories[name] for name in PREFERRED if name in repositories]
    remaining = [repo for name, repo in repositories.items() if name not in PREFERRED]
    return [*preferred, *remaining[:60]]


def main():
    now = datetime.now(ZoneInfo("Asia/Shanghai"))
    today = now.date()
    history = read("data/star-history.json")
    prior = history.get(max(history), {}) if history else {}
    candidates = []
    failures = 0
    for repo in discover(prior):
        try:
            item = candidate(repo)
        except (HTTPError, URLError, TimeoutError) as error:
            print(f"Could not inspect {repo['full_name']}: {error}")
            failures += 1
            continue
        if item:
            candidates.append(item)
    if not candidates or failures > len(candidates):
        raise RuntimeError("Too few candidate repositories could be inspected. Previous data was preserved.")

    day = today.isoformat()
    week_ago = (today - timedelta(days=7)).isoformat()
    beginning = (today - timedelta(days=14)).isoformat()
    baseline = history.get(week_ago, {})
    history = {date: stars for date, stars in history.items() if date >= beginning}
    candidates.sort(key=lambda item: (-item["stars"], item["repo"].lower()))
    current = {item["repo"]: item["stars"] for item in candidates}
    history[day] = {**history.get(day, {}), **current}
    # A net gain counts new stars minus removed stars over the sampled window.
    ranking = [
        {**item, "growth": item["stars"] - baseline[item["repo"]]}
        for item in candidates if item["repo"] in baseline and item["stars"] > baseline[item["repo"]]
    ]
    ranking.sort(key=lambda item: (-item["growth"], -item["stars"], item["repo"].lower()))

    trend = {
        "updated": now.strftime("%Y-%m-%d %H:%M"),
        "has_baseline": bool(baseline),
        "ranking": ranking[:12],
        "candidates": candidates[:12],
    }
    save("data/star-history.json", history)
    save("data/trending.json", trend)
    weekly_sources, seen = [], set()
    for item in [*trend["ranking"], *trend["candidates"]]:
        key = item["repo"].casefold()
        if key in seen:
            continue
        seen.add(key)
        weekly_sources.append(item)
        if len(weekly_sources) == 3:
            break
    cache_star_charts(weekly_sources)
    print(f"Collected {len(candidates)} Agent Skill repositories, {len(ranking)} with positive weekly growth")


if __name__ == "__main__":
    main()
