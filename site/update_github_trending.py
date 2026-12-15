"""Read GitHub's public weekly Trending page for the homepage preview.

GitHub has no documented Trending API; keep the last successful result if the
website changes or cannot be reached during a scheduled update.
"""
import json
import re
from base64 import b64decode
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from update_trending import github, skill_files

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "github-trending.json"
TRENDING_URL = "https://github.com/trending?since=weekly"
REPO_PATH = re.compile(r"^/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)$")
WEEKLY_STARS = re.compile(r"([\d,]+)\s+stars?\s+this\s+week", re.I)
NON_SKILL_FOLDERS = {"test", "tests", "fixture", "fixtures", "example", "examples", "template", "templates"}


class TrendingParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []
        self.article = None
        self.in_heading = False
        self.in_description = False
        self.description = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get("class", "").split()
        if tag == "article" and "Box-row" in classes:
            self.article = {"repo": "", "description": "", "weekly_stars": 0}
            self.text = []
            self.description = []
        if self.article is None:
            return
        if tag == "h2":
            self.in_heading = True
        elif tag == "p" and "col-9" in classes and "color-fg-muted" in classes:
            self.in_description = True
        elif tag == "a" and self.in_heading and not self.article["repo"]:
            match = REPO_PATH.fullmatch(attrs.get("href", ""))
            if match:
                self.article["repo"] = f"{match[1]}/{match[2]}"

    def handle_data(self, data):
        if self.article is None:
            return
        self.text.append(data)
        if self.in_description:
            self.description.append(data)

    def handle_endtag(self, tag):
        if self.article is None:
            return
        if tag == "h2":
            self.in_heading = False
        elif tag == "p":
            self.in_description = False
        elif tag == "article":
            self.article["description"] = " ".join(" ".join(self.description).split())[:220]
            match = WEEKLY_STARS.search(" ".join(self.text))
            if match:
                self.article["weekly_stars"] = int(match[1].replace(",", ""))
            if self.article["repo"] and self.article["repo"].casefold() not in {
                item["repo"].casefold() for item in self.items
            }:
                self.items.append(self.article)
            self.article = None
            self.in_heading = False
            self.in_description = False


def parse_trending(html):
    parser = TrendingParser()
    parser.feed(html)
    return parser.items


def skill_project(repo, paths):
    """Exclude unrelated apps that happen to ship a developer-only SKILL.md."""
    if not paths:
        return False
    name = repo["name"].casefold()
    context = " ".join([name, repo.get("description") or "", *(repo.get("topics") or [])]).casefold()
    dedicated = bool(re.search(r"\b(?:agent[- ]?)?skills?\b", context))
    repo_folder = name.removesuffix("-skill").removesuffix("-skills")
    direct_match = any(path == "SKILL.md" or path.rsplit("/", 2)[-2] in {name, repo_folder} for path in paths if "/" in path)
    return dedicated or len(paths) >= 3 or direct_match or "SKILL.md" in paths


def valid_skill_markdown(content):
    """Require a real Agent Skill declaration and an instruction body."""
    match = re.match(r"\A\ufeff?---\s*\n(.*?)\n---\s*\n(.*)", content, re.S)
    if not match:
        return False
    frontmatter, body = match.groups()
    name = re.search(r"(?m)^name:\s*(.+)$", frontmatter)
    description = re.search(r"(?m)^description:\s*(.+)$", frontmatter)
    if not name or not description:
        return False
    value = description.group(1).strip().strip("\"'")
    if value in {">", ">-", "|", "|-"}:
        rest = frontmatter[description.end():]
        value = next((line.strip() for line in rest.splitlines() if line.startswith("  ") and line.strip()), "")
    return bool(name.group(1).strip().strip("\"'")) and len(value) >= 8 and len(body.strip()) >= 40


def selectable_paths(tree):
    allowed = {entry["path"] for entry in tree.get("tree", ())
               if entry.get("type") == "blob" and entry.get("size", 0) <= 120000}
    return [path for path in skill_files(tree)
            if path in allowed and not NON_SKILL_FOLDERS.intersection(path.casefold().split("/")[:-1])]


def attach_skill_paths(items):
    """Verify a real skill in a skill-focused repository before showing it."""
    for item in items:
        item["skill_path"] = ""
        try:
            repo = github(f"/repos/{item['repo']}")
            branch = repo["default_branch"]
            tree = github(f"/repos/{item['repo']}/git/trees/{quote(branch, safe='')}", recursive=1)
            paths = selectable_paths(tree)
            if not skill_project(repo, paths):
                continue
            ordered = sorted(paths, key=lambda path: (path != "SKILL.md", not path.startswith("skills/"), path.count("/"), path.casefold()))
            for selected in ordered[:4]:
                manifest = github(f"/repos/{item['repo']}/contents/{quote(selected, safe='/')}", ref=branch)
                if manifest.get("encoding") != "base64":
                    continue
                content = b64decode(manifest.get("content") or "").decode("utf-8-sig", errors="replace")
                if valid_skill_markdown(content):
                    item["skill_path"] = selected
                    item["skill_ref"] = branch
                    break
        except (HTTPError, URLError, TimeoutError, KeyError, ValueError) as error:
            print(f"Could not check {item['repo']} for SKILL.md: {error}")
    return items


def main():
    request = Request(TRENDING_URL, headers={"User-Agent": "Mozilla/5.0 (compatible; skill-room/1.0)", "Accept": "text/html"})
    with urlopen(request, timeout=25) as response:
        items = parse_trending(response.read().decode("utf-8", errors="replace"))
    if not items:
        raise RuntimeError("GitHub Trending did not return any repositories; keeping the previous snapshot.")
    attach_skill_paths(items)
    payload = {
        "updated": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M"),
        "source": TRENDING_URL,
        "items": items,
    }
    temporary = OUTPUT.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(OUTPUT)
    print(f"Found {len(items)} repositories on GitHub Trending this week")


if __name__ == "__main__":
    main()
