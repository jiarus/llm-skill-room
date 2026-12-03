"""Find author-provided Chinese project READMEs and a short original-language introduction."""
import re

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
