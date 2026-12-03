"""Find and render author-provided Chinese project READMEs."""
import hashlib
import posixpath
import re
from pathlib import Path
from urllib.parse import quote, urlsplit

PREFERRED_READMES = (
    "README.cn.md", "README.zh-CN.md", "README.zh.md",
    "README-zh.md", "README_zh.md", "README.chinese.md",
    "docs/README.cn.md", "docs/README.zh-CN.md",
)


def choose_readme(paths):
    names = {str(path).casefold(): str(path) for path in paths}
    for candidate in PREFERRED_READMES:
        if candidate.casefold() in names:
            return names[candidate.casefold()]
    return names.get("readme.md", "")


def chinese_intro(markdown):
    in_code = False
    for block in re.split(r"\n\s*\n", str(markdown or "")):
        lines = block.strip().splitlines()
        if not lines:
            continue
        if lines[0].lstrip().startswith(("~~~", "```")):
            in_code = not in_code
            continue
        if in_code or any("<" in line or ">" in line for line in lines):
            continue
        if lines[0].lstrip().startswith(("#", "-", "*", "|", "!", "[!")):
            continue
        text = " ".join(line.strip() for line in lines)
        text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
        text = re.sub(r"[*_`]+", "", text)
        text = " ".join(text.split())
        if len(re.findall(r"[\u3400-\u9fff]", text)) >= 20:
            if len(text) > 340:
                end = next((pos + 1 for pos in range(180, min(len(text), 340)) if text[pos] in "。！？"), 300)
                text = text[:end].rstrip()
            return text
    return ""


def save_chinese_readme(root, repo, markdown):
    """Store one README per repository, rather than duplicating it per skill."""
    digest = hashlib.sha256(repo.casefold().encode("utf-8")).hexdigest()[:20]
    relative = f"data/project-readmes/{digest}.md"
    target = Path(root) / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    content = markdown.replace("\r\n", "\n").rstrip() + "\n"
    if not target.exists() or target.read_text(encoding="utf-8") != content:
        target.write_text(content, encoding="utf-8")
    return relative


def readable_readme(markdown, repo, revision, source_path):
    """Prepare README Markdown for the site's escaped renderer."""
    blocks = re.split(r"\n\s*\n", markdown.replace("\r\n", "\n"))
    start = next((index for index, block in enumerate(blocks) if chinese_intro(block)), 0)
    body = "\n\n".join(blocks[start:])
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    link = re.compile(r"(!?\[[^\]]*\]\()([^\s)]+)(\))")

    def absolute_link(match):
        target = match.group(2)
        parsed = urlsplit(target)
        if parsed.scheme or target.startswith(("#", "//")):
            return match.group(0)
        path = posixpath.normpath(posixpath.join(posixpath.dirname(source_path), parsed.path))
        if path.startswith("../") or path == "..":
            return match.group(0)
        kind = "raw.githubusercontent.com" if match.group(1).startswith("!") else "github.com"
        if kind == "github.com":
            destination = f"https://github.com/{repo}/blob/{revision}/{quote(path)}"
        else:
            destination = f"https://raw.githubusercontent.com/{repo}/{revision}/{quote(path)}"
        if parsed.fragment:
            destination += f"#{quote(parsed.fragment)}"
        return f"{match.group(1)}{destination}{match.group(3)}"

    output = []
    fenced = False
    for line in body.splitlines():
        if re.match(r"^\s*(`{3,}|~{3,})", line):
            fenced = not fenced
            output.append(line)
            continue
        if not fenced:
            line = re.sub(r"<br\s*/?>", "\n", line, flags=re.I)
            line = re.sub(r"</(?:tr|p|div|details|table)\s*>", "\n", line, flags=re.I)
            line = re.sub(r"</(?:td|th)\s*>", " | ", line, flags=re.I)
            line = re.sub(r"<[^>]*>", "", line)
            line = link.sub(absolute_link, line)
        output.append(line)
    return "\n".join(output).strip()

