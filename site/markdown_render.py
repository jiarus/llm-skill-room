"""A small, escaped Markdown renderer for public SKILL.md documents."""
import re
from html import escape


def inline_markdown(text):
    """Render common inline Markdown while keeping raw HTML inert."""
    tokens = []

    def protect(pattern, render):
        nonlocal text

        def replace(match):
            tokens.append(render(match))
            return f"@@SKILLMD{len(tokens) - 1}@@"

        text = pattern.sub(replace, text)

    protect(re.compile(r"`([^`]+)`"), lambda match: f"<code>{escape(match.group(1))}</code>")
    protect(
        re.compile(r"!\[([^\]]*)\]\((https://[^\s)]+)(?:\s+['\"][^)]*['\"])?\)"),
        lambda match: (f'<img src="{escape(match.group(2), quote=True)}" alt="{escape(match.group(1), quote=True)}" '
                       'loading="lazy" decoding="async" referrerpolicy="no-referrer">'),
    )
    protect(
        re.compile(r"\[([^\]]+)\]\((https://[^\s)]+)(?:\s+['\"][^)]*['\"])?\)"),
        lambda match: (f'<a href="{escape(match.group(2), quote=True)}" target="_blank" '
                       f'rel="noopener noreferrer">{escape(match.group(1))}</a>'),
    )
    content = escape(text)
    content = re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda match: f"<strong>{match.group(1) or match.group(2)}</strong>", content)
    content = re.sub(r"~~(.+?)~~", r"<del>\1</del>", content)
    content = re.sub(r"(?<!\*)\*([^*\n]+)\*|(?<!_)_([^_\n]+)_", lambda match: f"<em>{match.group(1) or match.group(2)}</em>", content)
    for index, token in enumerate(tokens):
        content = content.replace(f"@@SKILLMD{index}@@", token)
    return content


def restore_markdown_structure(markdown):
    """Recover common block boundaries flattened by translation models."""
    lines = str(markdown or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    restored = []
    fence = re.compile(r"^\s*(`{3,}|~{3,})")
    in_fence = False
    fence_char = ""
    fence_length = 0
    for raw in lines:
        marker = fence.match(raw)
        if marker:
            current = marker.group(1)
            if not in_fence:
                in_fence = True
                fence_char = current[0]
                fence_length = len(current)
            elif current[0] == fence_char and len(current) >= fence_length:
                in_fence = False
            restored.append(raw)
            continue
        if in_fence:
            restored.append(raw)
            continue

        code_tokens = []
        line = re.sub(r"`[^`\n]+`", lambda match: (code_tokens.append(match.group(0)) or f"SKILLINLINETOKEN{len(code_tokens) - 1}"), raw)
        line = re.sub(r"(?<!^)(#{1,6}\s+)", r"\n\n\1", line)
        line = re.sub(r"(?<=\S)([-+*])\s+(?=\S)", r"\n\1 ", line)
        line = re.sub(r"(?<=\S)(\d+[.)])\s+(?=\S)", r"\n\1 ", line)
        line = re.sub(r"(?<=\S)(>\s+)(?=\S)", r"\n\1", line)
        for index, token in enumerate(code_tokens):
            line = line.replace(f"SKILLINLINETOKEN{index}", token)
        restored.extend(line.split("\n"))
    return "\n".join(restored)


def render_skill_details(markdown):
    """Render headings, lists, tables, quotes, links, images, and code safely."""
    if not markdown:
        return '<p class="skill-doc-empty">作者没有提供更长的技能说明，可查看 GitHub 原文。</p>'

    markdown = restore_markdown_structure(markdown)
    lines = markdown.splitlines()
    list_marker = re.compile(r"^(\s*)([-+*]|\d+[.)])\s+(.*)$")
    fence_marker = re.compile(r"^\s*(`{3,}|~{3,})\s*([^\s`]*)?.*$")

    def table_cells(line):
        return [cell.strip() for cell in line.strip().strip("|").split("|")]

    def is_table_delimiter(line):
        cells = table_cells(line)
        return len(cells) > 1 and all(re.fullmatch(r":?-+:?", cell.replace(" ", "")) for cell in cells)

    def parse_list(list_lines, start):
        first = list_marker.match(list_lines[start])
        base_indent = len(first.group(1).expandtabs(4))
        list_tag = "ol" if first.group(2)[0].isdigit() else "ul"
        items = []
        index = start
        while index < len(list_lines):
            match = list_marker.match(list_lines[index])
            if not match:
                if (not list_lines[index].strip() and index + 1 < len(list_lines)
                        and list_marker.match(list_lines[index + 1])
                        and len(list_marker.match(list_lines[index + 1]).group(1).expandtabs(4)) >= base_indent):
                    index += 1
                    continue
                break
            indent = len(match.group(1).expandtabs(4))
            if indent < base_indent:
                break
            if indent > base_indent:
                if not items:
                    break
                nested, index = parse_list(list_lines, index)
                items[-1] += nested
                continue
            marker_tag = "ol" if match.group(2)[0].isdigit() else "ul"
            if marker_tag != list_tag:
                break
            value = match.group(3)
            task = re.match(r"^\[([ xX])\]\s+(.*)$", value)
            if task:
                checked = " checked" if task.group(1).lower() == "x" else ""
                value = f'<input type="checkbox" disabled{checked}> {inline_markdown(task.group(2))}'
            else:
                value = inline_markdown(value)
            items.append(f"<li>{value}")
            index += 1
            while index < len(list_lines) and list_lines[index].strip():
                if list_marker.match(list_lines[index]):
                    break
                if len(list_lines[index]) - len(list_lines[index].lstrip()) > base_indent:
                    items[-1] += f"<br>{inline_markdown(list_lines[index].strip())}"
                    index += 1
                else:
                    break
        return f"<{list_tag}>" + "".join(f"{item}</li>" for item in items) + f"</{list_tag}>", index

    def render_blocks(block_lines):
        blocks = []
        index = 0
        while index < len(block_lines):
            raw = block_lines[index]
            line = raw.strip()
            if not line:
                index += 1
                continue

            fence = fence_marker.match(raw)
            if fence:
                marker = fence.group(1)
                language = (fence.group(2) or "").lower()
                code = []
                index += 1
                while index < len(block_lines) and not re.match(rf"^\s*{re.escape(marker[0])}{{{len(marker)},}}\s*$", block_lines[index]):
                    code.append(block_lines[index])
                    index += 1
                if index < len(block_lines):
                    index += 1
                language_class = f' class="language-{escape(language, quote=True)}"' if re.fullmatch(r"[a-z0-9_+-]{1,30}", language) else ""
                blocks.append(f"<pre><code{language_class}>{escape(chr(10).join(code))}</code></pre>")
                continue

            heading = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
            if heading:
                tag = min(6, 2 + len(heading.group(1)))
                blocks.append(f"<h{tag}>{inline_markdown(heading.group(2))}</h{tag}>")
                index += 1
                continue

            if re.fullmatch(r"(?:-{3,}|\*{3,}|_{3,})", line):
                blocks.append("<hr>")
                index += 1
                continue

            if line.startswith(">"):
                quote = []
                while index < len(block_lines) and block_lines[index].strip().startswith(">"):
                    quote.append(re.sub(r"^\s*>\s?", "", block_lines[index]))
                    index += 1
                blocks.append(f"<blockquote>{render_blocks(quote)}</blockquote>")
                continue

            if index + 1 < len(block_lines) and "|" in line and is_table_delimiter(block_lines[index + 1].strip()):
                headers = table_cells(line)
                alignments = [
                    "center" if cell.startswith(":") and cell.endswith(":") else
                    "right" if cell.endswith(":") else "left"
                    for cell in table_cells(block_lines[index + 1].strip())
                ]
                rows = []
                index += 2
                while index < len(block_lines) and "|" in block_lines[index] and block_lines[index].strip():
                    rows.append(table_cells(block_lines[index]))
                    index += 1
                head = "".join(
                    f'<th scope="col" style="text-align:{alignments[i] if i < len(alignments) else "left"}">{inline_markdown(value)}</th>'
                    for i, value in enumerate(headers)
                )
                body = "".join("<tr>" + "".join(
                    f'<td style="text-align:{alignments[i] if i < len(alignments) else "left"}">{inline_markdown(value)}</td>'
                    for i, value in enumerate(row[:len(headers)])
                ) + "</tr>" for row in rows)
                blocks.append(f'<div class="markdown-table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')
                continue

            if list_marker.match(raw):
                result, index = parse_list(block_lines, index)
                blocks.append(result)
                continue

            paragraph = [line]
            index += 1
            while index < len(block_lines) and block_lines[index].strip():
                next_line = block_lines[index].strip()
                if (fence_marker.match(block_lines[index]) or re.match(r"^#{1,6}\s+", next_line)
                        or next_line.startswith(">") or list_marker.match(block_lines[index])
                        or re.fullmatch(r"(?:-{3,}|\*{3,}|_{3,})", next_line)
                        or (index + 1 < len(block_lines) and "|" in next_line and is_table_delimiter(block_lines[index + 1].strip()))):
                    break
                paragraph.append(next_line)
                index += 1
            blocks.append(f"<p>{inline_markdown(' '.join(paragraph))}</p>")
        return "".join(blocks)

    return render_blocks(lines)
