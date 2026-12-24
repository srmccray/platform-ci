"""Pure stdlib static Diataxis documentation HTML builder."""

from __future__ import annotations

import html
import re
import shutil
from pathlib import Path

_FRONTMATTER_RE = re.compile(r"\A---\n.*?\n---\n?", re.DOTALL)
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_ORDERED_RE = re.compile(r"^\d+\.\s+(.*)$")
_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_CODE_SPAN_RE = re.compile(r"`([^`]+)`")
_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
_ITALIC_RE = re.compile(r"\*([^*]+)\*")
_IGNORED_PREFIXES = ("http://", "https://", "mailto:", "file://", "#")
_SECTIONS = ("tutorials", "how-to", "reference", "explanation")
_PROJECT_INDEX_PATHS = (
    "project/adrs/REGISTRY.md",
    "project/product/REGISTRY.md",
    "project/user_stories/REGISTRY.md",
    "project/user_stories/PERSONAS.md",
    "project/backlog/ROADMAP.md",
    "project/backlog/PRIORITY.md",
    "project/SECURITY.md",
)

_CSS = (
    "body{font-family:system-ui,sans-serif;margin:0;display:flex;min-height:100vh;"
    "color:#1f2937;background:#f9fafb}"
    "nav{width:240px;padding:1.25rem;background:#111827;color:#f3f4f6;flex-shrink:0}"
    "nav h2{font-size:.95rem;text-transform:uppercase;color:#9ca3af;margin-top:1.2rem}"
    "nav a{display:block;color:#e5e7eb;text-decoration:none;padding:.2rem 0;font-size:.92rem}"
    "nav a:hover{text-decoration:underline}"
    "main{max-width:860px;padding:2rem;line-height:1.6}"
    "pre{background:#111827;color:#f9fafb;padding:.85rem;border-radius:6px;overflow-x:auto}"
    "code{background:#e5e7eb;padding:.1rem .3rem;border-radius:4px}"
    "pre code{background:transparent;padding:0}"
    "table{border-collapse:collapse;width:100%;margin:1rem 0}"
    "th,td{border:1px solid #d1d5db;padding:.45rem .65rem;text-align:left}"
    "blockquote{border-left:4px solid #6b7280;margin:1rem 0;padding-left:1rem;color:#4b5563}"
)


def normalize_base_url(base_url: str) -> str:
    """Normalize a GitHub Pages base_url to start and end with '/'."""
    cleaned = base_url.strip()
    if not cleaned or cleaned == "/":
        return "/"
    return f"/{cleaned.strip('/')}/"


def rewrite_markdown_link(href: str) -> str:
    """Rewrite relative .md links (with optional #fragment) to .html links."""
    stripped = href.strip()
    if not stripped or stripped.startswith(_IGNORED_PREFIXES):
        return stripped
    path_part, sep, frag = stripped.partition("#")
    if path_part.endswith(".md"):
        stem = path_part[:-3]
        if stem.endswith("/README") or stem == "README":
            stem = stem[: -len("README")] + "index"
        rewritten = f"{stem}.html"
        return f"{rewritten}{sep}{frag}" if sep else rewritten
    return stripped


def _format_inline(text: str) -> str:
    placeholders: list[str] = []

    def _stash_code(match: re.Match[str]) -> str:
        idx = len(placeholders)
        placeholders.append(f"<code>{html.escape(match.group(1))}</code>")
        return f"\x00CODE{idx}\x00"

    escaped = html.escape(_CODE_SPAN_RE.sub(_stash_code, text))

    def _replace_link(match: re.Match[str]) -> str:
        label = match.group(1)
        href = html.escape(rewrite_markdown_link(html.unescape(match.group(2))), quote=True)
        return f'<a href="{href}">{label}</a>'

    escaped = _LINK_RE.sub(_replace_link, escaped)
    escaped = _BOLD_RE.sub(r"<strong>\1</strong>", escaped)
    escaped = _ITALIC_RE.sub(r"<em>\1</em>", escaped)
    for idx, snippet in enumerate(placeholders):
        escaped = escaped.replace(f"\x00CODE{idx}\x00", snippet)
    return escaped


def _slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug or "section"


def _is_table_sep(line: str) -> bool:
    stripped = line.strip()
    return "|" in stripped and bool(re.match(r"^\|?[\s:|-]+\|?$", stripped))


def _split_table_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def render_markdown_to_html(md_text: str) -> str:
    """Render Markdown (headings, GFM tables, lists, blockquotes, fenced code) to HTML."""
    cleaned = _FRONTMATTER_RE.sub("", md_text, count=1)
    lines = cleaned.splitlines()
    out: list[str] = []
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        stripped = line.strip()
        if not stripped:
            idx += 1
            continue
        if stripped.startswith("```"):
            lang = html.escape(stripped[3:].strip())
            idx += 1
            code_lines: list[str] = []
            while idx < len(lines) and not lines[idx].strip().startswith("```"):
                code_lines.append(html.escape(lines[idx]))
                idx += 1
            cls = f' class="language-{lang}"' if lang else ""
            out.append(f"<pre><code{cls}>" + "\n".join(code_lines) + "</code></pre>")
            idx += 1
            continue
        if heading := _HEADING_RE.match(stripped):
            level = len(heading.group(1))
            title = heading.group(2).strip()
            out.append(f'<h{level} id="{_slugify(title)}">{_format_inline(title)}</h{level}>')
            idx += 1
            continue
        if "|" in stripped and idx + 1 < len(lines) and _is_table_sep(lines[idx + 1]):
            headers = _split_table_row(stripped)
            idx += 2
            out.append("<table><thead><tr>" + "".join(f"<th>{_format_inline(h)}</th>" for h in headers) + "</tr></thead><tbody>")
            while idx < len(lines) and "|" in lines[idx].strip():
                cells = _split_table_row(lines[idx])
                out.append("<tr>" + "".join(f"<td>{_format_inline(c)}</td>" for c in cells) + "</tr>")
                idx += 1
            out.append("</tbody></table>")
            continue
        if stripped.startswith("> "):
            quote_lines: list[str] = []
            while idx < len(lines) and lines[idx].strip().startswith("> "):
                quote_lines.append(_format_inline(lines[idx].strip()[2:]))
                idx += 1
            out.append("<blockquote><p>" + " ".join(quote_lines) + "</p></blockquote>")
            continue
        if stripped.startswith(("- ", "* ")):
            out.append("<ul>")
            while idx < len(lines) and lines[idx].strip().startswith(("- ", "* ")):
                out.append(f"<li>{_format_inline(lines[idx].strip()[2:])}</li>")
                idx += 1
            out.append("</ul>")
            continue
        if _ORDERED_RE.match(stripped):
            out.append("<ol>")
            while idx < len(lines) and (m := _ORDERED_RE.match(lines[idx].strip())):
                out.append(f"<li>{_format_inline(m.group(1))}</li>")
                idx += 1
            out.append("</ol>")
            continue
        para: list[str] = []
        while (
            idx < len(lines)
            and lines[idx].strip()
            and not lines[idx].strip().startswith(("#", "```", "> ", "- ", "* "))
            and not _ORDERED_RE.match(lines[idx].strip())
        ):
            para.append(_format_inline(lines[idx].strip()))
            idx += 1
        out.append("<p>" + " ".join(para) + "</p>")
    return "\n".join(out)


def _iter_doc_markdown_files(docs_dir: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(docs_dir.rglob("*.md")):
        rel_parts = path.relative_to(docs_dir).parts
        if any(part.startswith(".") for part in rel_parts):
            continue
        files.append(path)
    return files


def _extract_doc_title(md_path: Path, raw_text: str) -> str:
    if fm := _FRONTMATTER_RE.match(raw_text):
        for line in fm.group(0).splitlines():
            if line.strip().startswith("title:"):
                val = line.split(":", 1)[1].strip().strip("'\"")
                if val:
                    return val
    for line in raw_text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return md_path.stem.replace("-", " ").replace("_", " ").title()


def _build_nav_html(docs_dir: Path, pages: list[Path], base_url: str) -> str:
    grouped: dict[str, list[tuple[str, str]]] = {"root": [], **{sec: [] for sec in _SECTIONS}}
    for md in pages:
        rel = md.relative_to(docs_dir)
        if rel.parts[0] == "project":
            continue
        href = f"{base_url}{rel.with_suffix('.html').as_posix()}"
        label = _extract_doc_title(md, md.read_text(encoding="utf-8"))
        section = rel.parts[0] if len(rel.parts) > 1 and rel.parts[0] in _SECTIONS else "root"
        grouped[section].append((label, href))

    parts = ['<nav><strong>Navigation</strong>']
    for label, href in grouped["root"]:
        parts.append(f'<a href="{html.escape(href, quote=True)}">{html.escape(label)}</a>')
    for sec in _SECTIONS:
        if grouped[sec]:
            parts.append(f"<h2>{html.escape(sec.title())}</h2>")
            for label, href in grouped[sec]:
                parts.append(f'<a href="{html.escape(href, quote=True)}">{html.escape(label)}</a>')

    spec_links: list[tuple[str, str]] = []
    for rel_str in _PROJECT_INDEX_PATHS:
        candidate = docs_dir / rel_str
        if candidate.is_file():
            href = f"{base_url}{Path(rel_str).with_suffix('.html').as_posix()}"
            label = _extract_doc_title(candidate, candidate.read_text(encoding="utf-8"))
            spec_links.append((label, href))
    if spec_links:
        parts.append("<h2>Project Specs</h2>")
        for label, href in spec_links:
            parts.append(f'<a href="{html.escape(href, quote=True)}">{html.escape(label)}</a>')
    parts.append("</nav>")
    return "\n".join(parts)


def build_static_site(
    docs_dir: Path,
    out_dir: Path,
    *,
    base_url: str = "/",
    site_title: str = "Documentation",
    openapi_file: Path | None = None,
) -> list[Path]:
    """Compile Diataxis Markdown docs into static HTML pages."""
    norm_base = normalize_base_url(base_url)
    pages = _iter_doc_markdown_files(docs_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    nav_html = _build_nav_html(docs_dir, pages, norm_base)
    written: list[Path] = []

    for md in pages:
        rel_html = md.relative_to(docs_dir).with_suffix(".html")
        dest = out_dir / rel_html
        dest.parent.mkdir(parents=True, exist_ok=True)
        body_html = render_markdown_to_html(md.read_text(encoding="utf-8"))
        doc_html = (
            "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"<title>{html.escape(site_title)} — {html.escape(md.stem)}</title>"
            f"<style>{_CSS}</style></head><body>{nav_html}<main>{body_html}</main></body></html>\n"
        )
        dest.write_text(doc_html, encoding="utf-8")
        written.append(dest)

    api_src = openapi_file or (docs_dir / "openapi.json")
    if api_src and api_src.is_file():
        api_dest = out_dir / "openapi.json"
        shutil.copyfile(api_src, api_dest)
        written.append(api_dest)
    return written
