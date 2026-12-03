"""Mirror public GitHub Agent Skills and keep their provenance."""
import argparse
import hashlib
import io
import json
import os
import re
import stat
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

from update_trending import github, read, save
from readme_metadata import choose_readme, chinese_intro, save_chinese_readme

ROOT = Path(__file__).resolve().parents[1]
ARCHIVES = ROOT / "docs" / "downloads"
CATALOG_URL = "https://jiarus.github.io/llm-skill-room/"
ISSUE_TITLES = {"自动收录技能", "技能收录建议"}
REPO_PART = re.compile(r"[a-zA-Z0-9_.-]{1,100}")
SKILL_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
LICENSE_FILES = {"license", "license.txt", "license.md", "copying", "copying.txt", "copying.md"}
NOTICE_FILES = {"notice", "notice.txt", "notice.md"}
ARCHIVE_LIMIT = 32 * 1024 * 1024
SKILL_LIMIT = 4 * 1024 * 1024
SYNC_LIMIT = 96 * 1024 * 1024
MAX_SKILLS = 400
AUTO_SYNC_LIMIT = 100


class SourceError(ValueError):
    """The submitted source can't be imported."""


def parse_source(url):
    parsed = urlsplit(url)
    if (len(url) > 750 or parsed.scheme != "https" or parsed.netloc.lower() != "github.com"
            or parsed.query or parsed.fragment):
        raise SourceError("请提供公开的 GitHub 仓库或技能目录链接。")
    parts = [unquote(part) for part in parsed.path.strip("/").split("/")]
    if (len(parts) < 2 or len(parts) > 20
            or any(not REPO_PART.fullmatch(part) or part in {".", ".."} for part in parts[:2])):
        raise SourceError("GitHub 仓库链接格式有误。")
    owner, repo, *suffix = parts
    repo = repo.removesuffix(".git")
    if not repo or repo in {".", ".."}:
        raise SourceError("GitHub 仓库链接格式有误。")
    if suffix and (len(suffix) < 2 or suffix[0] not in {"tree", "blob"}
                   or any(not part or part in {".", ".."} or "/" in part or "\\" in part
                          or any(ord(char) < 32 for char in part) for part in suffix[1:])):
        raise SourceError("请选择 GitHub 仓库、分支、目录或 SKILL.md 文件。")
    if suffix and suffix[0] == "blob" and suffix[-1] != "SKILL.md":
        raise SourceError("文件链接需要指向 SKILL.md。")
    repo_key = f"{owner}/{repo}".lower()
    canonical = "/".join([repo_key, *(quote(part, safe="") for part in suffix)])
    return f"https://github.com/{canonical}", repo_key, suffix


@lru_cache(maxsize=24)
def repository(repo):
    try:
        result = github(f"/repos/{repo}")
    except HTTPError as error:
        if error.code == 404:
            raise SourceError("找不到公开 GitHub 仓库。") from error
        raise
    # Only the named public repository can become an import source.
    if result.get("private") or result["full_name"].lower() != repo:
        raise SourceError("请提交公开仓库的当前地址。")
    return result


@lru_cache(maxsize=64)
def resolve_ref(repo, ref):
    try:
        commits = github(f"/repos/{repo}/commits", sha=ref, per_page=1)
    except HTTPError as error:
        if error.code in {404, 422}:
            return None
        raise
    if commits and re.fullmatch(r"[0-9a-f]{40}", commits[0]["sha"]):
        return commits[0]["sha"]
    return None


def target_ref(repo, default, suffix):
    if not suffix:
        return default, "", resolve_ref(repo, default)
    kind, *parts = suffix
    if kind == "blob":
        parts.pop()
    for length in range(min(len(parts), 8), 0, -1):
        ref = "/".join(parts[:length])
        commit = resolve_ref(repo, ref)
        if commit:
            return ref, "/".join(parts[length:]), commit
    raise SourceError("找不到该 GitHub 分支、标签或版本。")


def safe_entry(name):
    parts = name.split("/")
    return all(
        part and part not in {".", ".."} and not part.endswith((" ", "."))
        and not any(char in part for char in '\\:*?"<>|')
        and all(ord(char) >= 32 for char in part)
        for part in parts
    )


@lru_cache(maxsize=2)
def upstream_archive(repo, commit):
    url = f"https://codeload.github.com/{repo}/zip/{commit}"
    request = Request(url, headers={"User-Agent": "llm-skill-room-import"})
    with urlopen(request, timeout=40) as response:
        payload = response.read(ARCHIVE_LIMIT + 1)
    if len(payload) > ARCHIVE_LIMIT:
        raise SourceError("源仓库压缩包超出自动同步容量。")
    try:
        with ZipFile(io.BytesIO(payload)) as archive:
            if len(archive.infolist()) > 40000:
                raise SourceError("源仓库包含过多文件。")
    except BadZipFile as error:
        raise SourceError("无法读取 GitHub 源仓库压缩包。") from error
    return payload


def archive_entries(archive):
    entries = {}
    for entry in archive.infolist():
        _, sep, name = entry.filename.partition("/")
        mode = stat.S_IFMT(entry.external_attr >> 16)
        if sep and not entry.is_dir() and mode in {0, stat.S_IFREG} and safe_entry(name):
            if name in entries:
                raise SourceError("源仓库压缩包包含重复文件。")
            entries[name] = entry
    return entries


def manifests(entries, scope):
    filename = f"{scope}/SKILL.md" if scope else "SKILL.md"
    if filename in entries:
        return [filename]
    prefix = f"{scope}/" if scope else ""
    candidates = sorted(path for path in entries if path.startswith(prefix) and path.endswith("/SKILL.md"))
    if not scope:
        catalog = [path for path in candidates if path.startswith("skills/")]
        if catalog:
            candidates = catalog
    # A skill may contain examples with their own manifests. Keep the outer skill.
    folders = {path.rpartition("/")[0] for path in candidates}
    return [
        path for path in candidates if not any(
            parent.as_posix() in folders for parent in Path(path).parent.parents
        )
    ]


def metadata(content, fallback):
    lines = content.splitlines()
    fields = {}
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            match = re.fullmatch(r"[a-z][\w-]*: *(.*)", line)
            if match:
                key, value = line.split(":", 1)
                fields[key] = value.strip().strip("\"'")
    title = next((line[2:].strip() for line in lines if line.startswith("# ") and line[2:].strip()), fallback)
    summary = " ".join(fields.get("summary", "").split())
    if not summary or summary[0] in ">|":
        summary = " ".join(fields.get("description", "").split())
    if not summary or summary[0] in ">|":
        summary = "查看 GitHub 上的技能说明、依赖和适用场景。"
    name = fields.get("name", "")
    if len(name) > 64 or not SKILL_NAME.fullmatch(name):
        name = fallback
    return name, title[:100], summary[:220], fields.get("license", "")


def skill_body(content):
    lines = content.splitlines()
    if lines and lines[0].strip() == "---":
        end = next((index for index, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
        if end is not None:
            lines = lines[end + 1:]
    while lines and not lines[0].strip():
        lines.pop(0)
    if lines and lines[0].startswith("# "):
        lines.pop(0)
    return "\n".join(lines).strip()


def local_names(entries, folder, filenames):
    prefix = f"{folder}/" if folder else ""
    return [path for path in entries if path.startswith(prefix) and "/" not in path[len(prefix):]
            and path[len(prefix):].lower() in filenames]


def source_policy(archive, entries, folder):
    ancestors = [folder]
    while ancestors[-1]:
        ancestors.append(ancestors[-1].rpartition("/")[0])
    for ancestor in ancestors:
        files = local_names(entries, ancestor, LICENSE_FILES)
        if not files:
            continue
        names = set()
        for file in files:
            if entries[file].file_size > 65000:
                return None, []
            license_text = archive.read(entries[file]).decode("utf-8", errors="replace").lower()
            if ("permission is hereby granted, free of charge" in license_text
                    and "the software is provided" in license_text and "copyright" in license_text):
                names.add("MIT")
            elif ("apache license" in license_text and "version 2.0" in license_text
                  and "limitation of liability" in license_text):
                names.add("Apache-2.0")
            else:
                return None, []
        if len(names) == 1:
            notices = local_names(entries, ancestor, NOTICE_FILES)
            return names.pop(), sorted(files + notices)
    return None, []


def source_url(repo, commit, folder):
    path = f"/{quote(folder)}" if folder else ""
    return f"https://github.com/{repo}/tree/{commit}{path}"


def archive_files(entries, folder):
    if not folder:
        # Root skills may reference any repository folder, not only conventional
        # scripts/references/assets names. Mirror the whole repository or fall
        # back to the author's archive when the mirror limit is exceeded.
        return list(entries)
    prefix = f"{folder}/"
    return [name for name in entries if name.startswith(prefix)]


def mirror_bytes(archive, entries, folder, name, included, source):
    files = set(archive_files(entries, folder))
    files.update(included)
    size = sum(entries[file].file_size for file in files)
    if size > SKILL_LIMIT or len(files) > 400:
        return None
    output = io.BytesIO()
    seen = set()
    with ZipFile(output, "w") as zipped:
        for original in sorted(files):
            if original in included and folder and not original.startswith(f"{folder}/"):
                path = original.rsplit("/", 1)[-1]
            else:
                path = original[len(folder) + 1:] if folder else original
            if path.casefold() in seen:
                return None
            seen.add(path.casefold())
            entry = ZipInfo(f"{name}/{path}")
            entry.external_attr = 0o100644 << 16
            zipped.writestr(entry, archive.read(entries[original]), compress_type=ZIP_DEFLATED)
        provenance = "UPSTREAM.txt" if "upstream.txt" not in seen else "SKILL-ROOM-SOURCE.txt"
        if provenance.casefold() not in seen:
            zipped.writestr(
                f"{name}/{provenance}", f"Source: {source}\nFiles redistributed from the pinned GitHub commit.\n"
            )
    return output.getvalue()


def has_unmirrorable_entries(archive, folder):
    prefix = f"{folder}/" if folder else ""
    for entry in archive.infolist():
        _, sep, path = entry.filename.partition("/")
        if (sep and not entry.is_dir() and path.startswith(prefix)
                and (not safe_entry(path) or stat.S_IFMT(entry.external_attr >> 16) not in {0, stat.S_IFREG})):
            return True
    return False


def import_source(url, previous, existing, curated, budget):
    url, repo, suffix = parse_source(url)
    data = repository(repo)
    ref, scope, commit = target_ref(repo, data["default_branch"], suffix)
    if not commit:
        raise SourceError("该仓库还没有可读取的版本。")
    if (commit == previous.get("commit")
            and set(previous["ids"]) <= (existing.keys() | curated.keys())
            and all(existing[skill_id].get("details") or existing[skill_id].get("archive")
                    for skill_id in previous["ids"] if skill_id in existing)
            and all(existing[skill_id].get("path") or existing[skill_id].get("bundle_schema") == 2
                    for skill_id in previous["ids"] if skill_id in existing)
            and all(not existing[skill_id].get("repo_readme_zh")
                    or (existing[skill_id].get("repo_readme_local")
                        and (ROOT / existing[skill_id]["repo_readme_local"]).is_file())
                    for skill_id in previous["ids"] if skill_id in existing)):
        stars = data["stargazers_count"]
        refreshed = {
            skill_id: {**existing[skill_id], "stars": stars, "repo_updated_at": data.get("pushed_at", ""),
                       "repo_description": " ".join((data.get("description") or "").split())[:300]}
            for skill_id in previous["ids"] if skill_id in existing
        }
        return {**previous, "stars": stars}, refreshed, {}
    selected_ref = "" if ref == data["default_branch"] else ref
    items, packages = {}, {}
    matched = []
    with ZipFile(io.BytesIO(upstream_archive(repo, commit))) as archive:
        entries = archive_entries(archive)
        readme_path = choose_readme(
            path for path, entry in entries.items() if entry.file_size <= 150000
        )
        readme_text = archive.read(entries[readme_path]).decode("utf-8-sig", errors="replace") if readme_path else ""
        readme_intro = chinese_intro(readme_text)
        readme_local = save_chinese_readme(ROOT, repo, readme_text) if readme_intro else ""
        paths = manifests(entries, scope)
        if not paths:
            raise SourceError("该位置没有找到 SKILL.md。请检查链接是否指向技能目录。")
        print(f"Discovered {len(paths)} standalone skill manifests in {repo}")
        if len(paths) > MAX_SKILLS:
            raise SourceError("仓库的技能数量超出一次同步容量，请提交具体技能目录。")
        for manifest in paths:
            if entries[manifest].file_size > 128000:
                continue
            folder = manifest.rpartition("/")[0]
            fallback = (folder.rpartition("/")[2] or data["name"]).lower()
            if not SKILL_NAME.fullmatch(fallback) or len(fallback) > 64:
                fallback = "imported-skill"
            content = archive.read(entries[manifest]).decode("utf-8-sig", errors="replace")
            name, title, summary, declared_license = metadata(content, fallback)
            curated_id = next(
                (key for key, item in curated.items()
                 if item["repo"].lower() == repo and item["path"] == folder and not selected_ref), None
            )
            if curated_id:
                matched.append(curated_id)
                continue
            digest = hashlib.sha256(f"{repo}/{selected_ref}/{folder}".encode()).hexdigest()[:10]
            slug = f"github-{name}-{digest}"
            license_name, included = source_policy(archive, entries, folder)
            if (license_name and declared_license and declared_license.casefold() != license_name.casefold()
                    and not (license_name == "MIT" and declared_license.upper() == "MIT-0")
                    and not re.fullmatch(r"(?:complete terms in|see) (?:license|copying)(?:\.(?:txt|md))?\.?", declared_license, re.I)):
                license_name = None
            url_at_commit = source_url(repo, commit, folder)
            item = {
                "id": slug, "name": name, "title": title, "summary": summary,
                "repo": data["full_name"], "path": folder, "ref": selected_ref,
                "commit": commit, "license": license_name, "url": url_at_commit,
                "default_branch": data["default_branch"], "stars": data["stargazers_count"],
                "repo_updated_at": data.get("pushed_at", ""),
                "repo_description": " ".join((data.get("description") or "").split())[:300],
                "repo_intro_zh": readme_intro,
                "repo_readme_zh": readme_path if readme_intro else "",
                "repo_readme_local": readme_local,
                "details": skill_body(content),
                "bundle_schema": 2,
                "skill_file_count": len(archive_files(entries, folder)),
            }
            if license_name:
                # Skipping unsafe names or flattening symlinks would break the skill.
                package = None if has_unmirrorable_entries(archive, folder) else mirror_bytes(
                    archive, entries, folder, name, included, url_at_commit
                )
                if package:
                    filename = f"{slug}-{commit[:12]}.zip"
                    packages[filename] = package
                    item["archive"] = filename
                else:
                    item["link_reason"] = "文件较多或包含特殊链接，请下载作者仓库的完整 ZIP。"
            else:
                item["link_reason"] = "下载作者仓库的完整 ZIP，保留技能目录中的全部文件。"
            items[slug] = item
            matched.append(slug)
    if not matched:
        raise SourceError("未发现可读取的 SKILL.md。")
    if sum(len(package) for package in packages.values()) > budget:
        raise SourceError("这次同步的文件总量超出容量，请提交具体技能目录。")
    return {"commit": commit, "ids": matched}, items, packages


def incoming_issues(repo):
    issues = github(f"/repos/{repo}/issues", state="open", sort="created", direction="asc", per_page=100)
    return [
        (issue["number"], (issue.get("body") or "").strip())
        for issue in issues if "pull_request" not in issue and issue["title"] in ISSUE_TITLES
    ][:5]


def trending_sources(state, curated, requests):
    if os.getenv("GITHUB_EVENT_NAME") == "issues":
        return []

    known_skills = {
        (item["repo"].casefold(), item.get("path", ""))
        for item in state["skills"].values()
    }
    known_skills.update(
        (item["repo"].casefold(), item.get("path", ""))
        for item in curated.values()
    )
    manual_repos = set()
    for url in [*state["sources"], *requests, *read("site/sync-sources.json")]:
        try:
            manual_repos.add(parse_source(url)[1])
        except SourceError:
            continue

    trending = read("data/trending.json")
    candidates = [*trending.get("ranking", []), *trending.get("candidates", [])]
    selected = []
    for item in candidates:
        try:
            canonical, repo, _ = parse_source(item["url"])
        except (KeyError, SourceError):
            continue
        identity = (repo, item.get("path", ""))
        if repo in manual_repos or identity in known_skills:
            continue
        known_skills.add(identity)
        selected.append(canonical)
        if len(selected) == AUTO_SYNC_LIMIT:
            break
    return selected


def safe_write(path, content):
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(content)
    tmp.replace(path)


def sync(report_path, submitted):
    state = read("data/imported.json")
    curated = {skill["id"]: skill for skill in read("site/catalog.json") if "repo" in skill}
    sources = set(read("site/sync-sources.json"))
    if submitted:
        sources.add(submitted)
    requests = {}
    for number, url in incoming_issues(os.environ["GITHUB_REPOSITORY"]):
        requests.setdefault(url, []).append(number)
    trending = read("data/trending.json")
    featured_ids = set(read("data/featured.json").get("ids", []))
    top_skills = {
        (item.get("repo", "").casefold(), item.get("path", ""))
        for item in trending.get("candidates", [])[:100]
    }
    for url, source in list(state["sources"].items()):
        if not source.get("automatic"):
            continue
        ids = source.get("ids", [])
        still_trending = any(
            (state["skills"].get(skill_id, {}).get("repo", "").casefold(),
             state["skills"].get(skill_id, {}).get("path", "")) in top_skills
            for skill_id in ids
        )
        if not still_trending and not featured_ids.intersection(ids):
            del state["sources"][url]
    active_ids = {skill_id for source in state["sources"].values() for skill_id in source.get("ids", [])}
    state["skills"] = {key: value for key, value in state["skills"].items() if key in active_ids}

    refresh = sorted(state["sources"], key=lambda url: state["sources"][url].get("checked", ""))[:12]
    automatic = trending_sources(state, curated, requests)
    pinned_urls = set()
    for url in [*sources, *requests]:
        try:
            pinned_urls.add(parse_source(url)[0])
        except SourceError:
            continue
    automatic_urls = set(automatic)
    attempts = dict.fromkeys([*requests, *sorted(sources), *automatic, *refresh])
    budget = SYNC_LIMIT
    reports = []
    checked = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    for url in attempts:
        try:
            canonical, repo, _ = parse_source(url)
            previous = state["sources"].get(canonical, {})
            result, items, packages = import_source(
                canonical, previous, state["skills"], curated, budget
            )
        except SourceError as error:
            if url in sources:
                print(f"Requested source could not be synchronized: {error}")
            reports.extend((number, str(error)) for number in requests.get(url, []))
            continue
        except (HTTPError, URLError, TimeoutError, BadZipFile) as error:
            print(f"Upstream read failed: {type(error).__name__}; will retry on the next run.")
            continue
        ARCHIVES.mkdir(parents=True, exist_ok=True)
        for filename, content in packages.items():
            safe_write(ARCHIVES / filename, content)
            budget -= len(content)
        for skill_id, item in items.items():
            old = state["skills"].get(skill_id, {})
            item["added_at"] = old.get("added_at") or checked
        state["skills"].update(items)
        previous_source = state["sources"].get(canonical, {})
        state["sources"][canonical] = {
            **result,
            "checked": checked,
            "pinned": canonical in pinned_urls or previous_source.get("pinned", False),
            "automatic": canonical in automatic_urls or previous_source.get("automatic", False),
        }
        for number in requests.get(url, []):
            ids = result["ids"]
            link = f"{CATALOG_URL}skills/{ids[0]}/" if len(ids) == 1 else f"{CATALOG_URL}catalog/?repo={quote(repo, safe='')}"
            reports.append((number, f"已收录 {len(ids)} 个技能。网页发布后可查看：[打开技能小屋]({link})。"))
        print(f"Synchronized {repo}: {len(result['ids'])} skills ({len(packages)} new packages)")
    current = {skill_id for source in state["sources"].values() for skill_id in source["ids"]}
    state["skills"] = {key: value for key, value in state["skills"].items() if key in current}
    save("data/imported.json", state)
    report_path.write_text(json.dumps(reports, ensure_ascii=False), encoding="utf-8")


def report(path):
    target = os.environ["GITHUB_REPOSITORY"]
    for number, message in json.loads(path.read_text(encoding="utf-8")):
        endpoint = f"https://api.github.com/repos/{target}/issues/{int(number)}"
        for method, url, payload in (
            ("POST", f"{endpoint}/comments", {"body": message}),
            ("PATCH", endpoint, {"state": "closed"}),
        ):
            request = Request(
                url, method=method, data=json.dumps(payload).encode(),
                headers={
                    "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                    "Content-Type": "application/json",
                    "Accept": "application/vnd.github+json",
                    "User-Agent": "llm-skill-room-import",
                    "X-GitHub-Api-Version": "2022-11-28",
                },
            )
            with urlopen(request, timeout=20) as response:
                response.read()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", action="store_true")
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    if args.report:
        report(args.results)
    else:
        sync(args.results, os.getenv("SKILL_IMPORT_URL", "").strip())

