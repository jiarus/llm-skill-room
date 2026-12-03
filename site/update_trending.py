"""Discover public Agent Skills and compute rolling 7-day net Star growth."""
import hashlib
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from base64 import b64decode
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from readme_metadata import choose_readme, chinese_intro, save_chinese_readme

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


def github(path, api_version="2022-11-28", **query):
    params = "?" + urlencode(query) if query else ""
    request = Request(
        f"https://api.github.com{path}{params}",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "User-Agent": "llm-skill-room-weekly",
            "X-GitHub-Api-Version": api_version,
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



def recent_star_growth(repo, today):
    """Sum GitHub's aggregated star counts for the most recent seven calendar days."""
    buckets = github(
        f"/repos/{repo}/stargazers/history",
        api_version="2026-03-10",
        per_page=2,
    )
    if not isinstance(buckets, list):
        raise ValueError("GitHub returned an invalid star-history response")
    first_day = today - timedelta(days=6)
    growth = 0
    for bucket in buckets:
        try:
            week_start = datetime.fromtimestamp(int(bucket["week"]), timezone.utc).date()
        except (KeyError, TypeError, ValueError, OSError):
            continue
        for offset, count in enumerate(bucket.get("days", ())[:7]):
            event_day = week_start + timedelta(days=offset)
            if first_day <= event_day <= today:
                try:
                    growth += max(0, int(count))
                except (TypeError, ValueError):
                    continue
    return growth

def read(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def save(relative, value):
    target = ROOT / relative
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)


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
        main_skill = f"skills/{repo['name']}/SKILL.md".casefold()
        selected = next((path for path in paths if path.casefold() == main_skill), None)
    if selected not in paths:
        selected = min(paths, key=lambda path: (path != "SKILL.md", not path.startswith("skills/"), path.count("/"), path.casefold()))
    folder = selected.rsplit("/", 1)[0] if "/" in selected else ""
    skill_name = folder.rsplit("/", 1)[-1] if folder else repo["name"]
    if not SKILL_NAME.fullmatch(skill_name):
        skill_name = repo["name"]
    manifest = github(f"/repos/{name}/contents/{quote(selected, safe='/')}", ref=branch)
    if manifest.get("encoding") == "base64":
        content = b64decode(manifest.get("content", "")).decode("utf-8-sig", errors="replace")
    elif manifest.get("download_url"):
        request = Request(manifest["download_url"], headers={"User-Agent": "llm-skill-room-weekly"})
        with urlopen(request, timeout=30) as response:
            content = response.read().decode("utf-8-sig", errors="replace")
    else:
        content = ""
    fields = {}
    lines = content.splitlines()
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            match = re.fullmatch(r"([a-z][\w-]*):\s*(.*)", line)
            if match:
                fields[match.group(1)] = match.group(2).strip().strip("\"'")
    heading = next((line[2:].strip() for line in lines if line.startswith("# ") and line[2:].strip()), "")
    declared_name = fields.get("name", "")
    if SKILL_NAME.fullmatch(declared_name):
        skill_name = declared_name
    summary = fields.get("summary", "").strip()
    description = (summary if summary and summary[0] not in ">|" else fields.get("description", "")) or repo.get("description") or ""
    detail_lines = lines
    if detail_lines and detail_lines[0].strip() == "---":
        end_frontmatter = next((index for index, line in enumerate(detail_lines[1:], 1) if line.strip() == "---"), None)
        if end_frontmatter is not None:
            detail_lines = detail_lines[end_frontmatter + 1:]
    while detail_lines and (not detail_lines[0].strip() or detail_lines[0].strip() == f"# {heading}"):
        detail_lines = detail_lines[1:]
    details = "\n".join(detail_lines).strip()
    readme_path = choose_readme(
        entry["path"] for entry in tree["tree"]
        if entry.get("type") == "blob" and entry.get("size", 0) <= 150000
    )
    readme_intro = ""
    readme_local = ""
    if readme_path:
        try:
            readme = github(f"/repos/{name}/contents/{quote(readme_path, safe='/')}", ref=branch)
            if readme.get("encoding") == "base64":
                readme_text = b64decode(readme.get("content", "")).decode("utf-8-sig", errors="replace")
                readme_intro = chinese_intro(readme_text)
                if readme_intro:
                    readme_local = save_chinese_readme(ROOT, name, readme_text)
        except (HTTPError, URLError, TimeoutError, KeyError, ValueError) as error:
            print(f"Could not inspect project README for {name}: {error}")
    license_info = repo.get("license") or {}
    destination = "tree" if folder else "blob"
    source = folder or selected
    return {
        "repo": name,
        "name": skill_name[:64],
        "title": (heading or skill_name.replace("-", " ").title())[:100],
        "description": " ".join(description.split())[:220],
        "repo_description": " ".join((repo.get("description") or "").split())[:300],
        "repo_intro_zh": readme_intro,
        "repo_readme_zh": readme_path if readme_intro else "",
        "repo_readme_local": readme_local,
        "details": details,
        "url": f"https://github.com/{name}/{destination}/{quote(branch, safe='')}/{quote(source)}",
        "path": folder,
        "ref": branch,
        "license": license_info.get("spdx_id", ""),
        "stars": repo["stargazers_count"],
        "repo_updated_at": repo.get("pushed_at", ""),
    }


def discover(last_snapshot):
    repositories = {}
    for term, sort in QUERIES:
        response = github("/search/repositories", q=term, sort=sort, per_page=100)
        for repo in response["items"]:
            if REPO_NAME.fullmatch(repo["full_name"]):
                repositories.setdefault(repo["full_name"], repo)

    # Keep measuring yesterday's candidates even if they slide down search results.
    for name in dict.fromkeys([*PREFERRED, *list(last_snapshot)]):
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
    return sorted(repositories.values(), key=lambda repo: (-repo["stargazers_count"], repo["full_name"].casefold()))[:400]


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
            if len(candidates) == 100:
                break
    if not candidates or failures > len(candidates):
        raise RuntimeError("Too few candidate repositories could be inspected. Previous data was preserved.")

    # Use GitHub's aggregated daily Star history instead of inferring growth from local snapshots.
    history_successes = 0
    history_failures = 0
    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = {executor.submit(recent_star_growth, item["repo"], today): item for item in candidates}
        for future in as_completed(futures):
            item = futures[future]
            try:
                item["growth"] = future.result()
                history_successes += 1
            except (HTTPError, URLError, TimeoutError, ValueError, KeyError, json.JSONDecodeError, OSError, OverflowError) as error:
                print(f"Could not read Star history for {item['repo']}: {error}")
                history_failures += 1

    details_dir = ROOT / "data" / "skill-details"
    details_dir.mkdir(parents=True, exist_ok=True)
    current_details = set()
    for item in candidates:
        details = item.pop("details", "")
        digest = hashlib.sha256(
            f"{item['repo'].casefold()}\0{item.get('path', '')}".encode("utf-8")
        ).hexdigest()[:20]
        relative = f"data/skill-details/{digest}.md"
        target = ROOT / relative
        current_details.add(target)
        if not target.is_file() or target.read_text(encoding="utf-8") != details:
            target.write_text(details, encoding="utf-8")
        item["details_path"] = relative
    for previous in details_dir.glob("*.md"):
        if previous not in current_details:
            previous.unlink()

    day = today.isoformat()
    beginning = (today - timedelta(days=14)).isoformat()
    history = {date: stars for date, stars in history.items() if date >= beginning}
    candidates.sort(key=lambda item: (-item["stars"], item["repo"].lower()))
    current = {item["repo"]: item["stars"] for item in candidates}
    history[day] = {**history.get(day, {}), **current}

    ranking = [item for item in candidates if isinstance(item.get("growth"), int)]
    ranking.sort(key=lambda item: (-item["growth"], -item["stars"], item["repo"].lower()))
    trend = {
        "updated": now.strftime("%Y-%m-%d %H:%M"),
        "has_baseline": history_successes > 0,
        "star_history_source": "github",
        "star_history_partial": history_failures > 0,
        "ranking": ranking,
        "candidates": candidates[:100],
    }
    save("data/star-history.json", history)
    save("data/trending.json", trend)
    print(
        f"Collected {len(candidates)} Agent Skill repositories; "
        f"read GitHub Star history for {history_successes}, failed for {history_failures}; "
        f"ranked {len(ranking)} repositories by the latest 7 days"
    )


if __name__ == "__main__":
    main()

