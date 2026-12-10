"""Corpus loading and document chunking strategies."""

from __future__ import annotations

import re
from pathlib import Path

from rag_lab.models import Chunk, Document

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)
HEADING_RE = re.compile(r"^(#{1,3})\s+(.+)$", re.MULTILINE)


def parse_document(path: Path) -> Document:
    """Parse a markdown file with simple YAML frontmatter into a Document."""
    raw = path.read_text(encoding="utf-8")
    match = FRONTMATTER_RE.match(raw)
    meta: dict[str, str] = {}
    body = raw
    if match:
        header_block, body = match.group(1), match.group(2).strip()
        for line in header_block.splitlines():
            if ":" in line:
                key, val = line.split(":", 1)
                meta[key.strip()] = val.strip()

    doc_id = meta.get("doc_id") or path.stem
    return Document(
        doc_id=doc_id,
        title=meta.get("title", doc_id),
        category=meta.get("category", "general"),
        version=meta.get("version", "v1.0"),
        effective_date=meta.get("effective_date", "1970-01-01"),
        body=body,
        path=str(path),
    )


def load_corpus(corpus_dir: Path) -> list[Document]:
    """Load all markdown documents from corpus_dir sorted by filename."""
    paths = sorted(corpus_dir.glob("*.md"))
    if not paths:
        raise FileNotFoundError(f"No markdown corpus files found in {corpus_dir}")
    return [parse_document(p) for p in paths]


def _chunk_fixed_window(doc: Document, chunk_size: int, chunk_overlap: int) -> list[Chunk]:
    """Split a document into fixed character windows with overlap."""
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")
    text = doc.body
    step = chunk_size - chunk_overlap
    chunks: list[Chunk] = []
    idx = 0
    pos = 0
    while pos < len(text):
        end = min(len(text), pos + chunk_size)
        slice_text = text[pos:end].strip()
        if slice_text:
            chunks.append(
                Chunk(
                    chunk_id=f"{doc.doc_id}#c{idx:02d}",
                    doc_id=doc.doc_id,
                    title=doc.title,
                    section="window",
                    version=doc.version,
                    effective_date=doc.effective_date,
                    text=slice_text,
                    char_start=pos,
                    char_end=end,
                )
            )
            idx += 1
        if end == len(text):
            break
        pos += step
    return chunks


def _split_markdown_sections(body: str) -> list[tuple[str, str, int, int]]:
    """Split markdown text into (section_title, section_text, start, end) spans."""
    matches = list(HEADING_RE.finditer(body))
    if not matches:
        return [("Overview", body.strip(), 0, len(body))]

    sections: list[tuple[str, str, int, int]] = []
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        section_title = m.group(2).strip()
        section_text = body[start:end].strip()
        if section_text:
            sections.append((section_title, section_text, start, end))
    return sections


def _chunk_heading_aware(doc: Document, chunk_size: int, chunk_overlap: int) -> list[Chunk]:
    """Split by markdown sections and prepend document title/version context to each chunk."""
    sections = _split_markdown_sections(doc.body)
    chunks: list[Chunk] = []
    idx = 0
    for section_title, section_text, sec_start, sec_end in sections:
        prefix = f"[{doc.title} ({doc.version}, effective {doc.effective_date}) | {section_title}]\n"
        if len(section_text) <= chunk_size:
            chunks.append(
                Chunk(
                    chunk_id=f"{doc.doc_id}#c{idx:02d}",
                    doc_id=doc.doc_id,
                    title=doc.title,
                    section=section_title,
                    version=doc.version,
                    effective_date=doc.effective_date,
                    text=prefix + section_text,
                    char_start=sec_start,
                    char_end=sec_end,
                )
            )
            idx += 1
            continue

        # Sub-split long sections on paragraph boundaries when possible.
        step = max(100, chunk_size - chunk_overlap)
        pos = 0
        while pos < len(section_text):
            end = min(len(section_text), pos + chunk_size)
            sub_text = section_text[pos:end].strip()
            if sub_text:
                chunks.append(
                    Chunk(
                        chunk_id=f"{doc.doc_id}#c{idx:02d}",
                        doc_id=doc.doc_id,
                        title=doc.title,
                        section=section_title,
                        version=doc.version,
                        effective_date=doc.effective_date,
                        text=prefix + sub_text,
                        char_start=sec_start + pos,
                        char_end=sec_start + end,
                    )
                )
                idx += 1
            if end == len(section_text):
                break
            pos += step
    return chunks


def chunk_corpus(
    docs: list[Document],
    strategy: str = "heading",
    chunk_size: int = 700,
    chunk_overlap: int = 100,
) -> list[Chunk]:
    """Chunk all documents using the selected strategy ('fixed' or 'heading')."""
    if strategy not in {"fixed", "heading"}:
        raise ValueError(f"Unknown chunking strategy: {strategy!r}")

    fn = _chunk_fixed_window if strategy == "fixed" else _chunk_heading_aware
    all_chunks: list[Chunk] = []
    for doc in docs:
        all_chunks.extend(fn(doc, chunk_size=chunk_size, chunk_overlap=chunk_overlap))
    return all_chunks
