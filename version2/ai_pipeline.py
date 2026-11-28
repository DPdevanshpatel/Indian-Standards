import asyncio
import io
import os
import re
from typing import Any

import docx
import pymupdf
from sentence_transformers import SentenceTransformer

HF_TOKEN = os.getenv("HF_TOKEN")
HF_EMBEDDING_MODEL = os.getenv("HF_EMBEDDING_MODEL", "BAAI/bge-base-en-v1.5")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "768"))
MATCH_MIN_SIMILARITY = float(os.getenv("MATCH_MIN_SIMILARITY", "0.45"))

_MODEL: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _MODEL
    if _MODEL is None:
        _MODEL = SentenceTransformer(HF_EMBEDDING_MODEL, token=HF_TOKEN)
    return _MODEL


def _encode_sync(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    vectors = _get_model().encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return [vec.tolist() for vec in vectors]


async def embed_texts(texts: list[str]) -> list[list[float]]:
    return await asyncio.to_thread(_encode_sync, texts)


def _extract_pages_from_bytes(filename: str, raw_bytes: bytes) -> list[tuple[int, str]]:
    """Returns [(page_number_1_based, page_text), ...] for PDF or DOCX."""
    ext = os.path.splitext(filename.lower())[1]

    if ext == ".pdf":
        pages: list[tuple[int, str]] = []
        with pymupdf.open(stream=raw_bytes, filetype="pdf") as doc:
            for idx, page in enumerate(doc, start=1):
                txt = page.get_text("text").strip()
                if txt:
                    pages.append((idx, txt))
        return pages

    if ext == ".docx":
        document = docx.Document(io.BytesIO(raw_bytes))
        parts: list[str] = []
        for p in document.paragraphs:
            cleaned = re.sub(r"\s+", " ", p.text).strip()
            if cleaned:
                parts.append(cleaned)
        for table in document.tables:
            for row in table.rows:
                row_txt = " | ".join(
                    re.sub(r"\s+", " ", cell.text).strip() for cell in row.cells if cell.text.strip()
                )
                if row_txt:
                    parts.append(row_txt)
        joined = "\n".join(parts)
        return [(1, joined)] if joined else []

    txt = raw_bytes.decode("utf-8", errors="ignore").strip()
    return [(1, txt)] if txt else []


def extract_requirements(filename: str, raw_bytes: bytes) -> list[dict[str, Any]]:
    """Extracts candidate technical requirement lines/sentences with real page numbers."""
    pages = _extract_pages_from_bytes(filename, raw_bytes)
    spec_terms = (
        "shall", "must", "grade", "fe ", "m ", "ip6", "mm", "kn", "mpa",
        "cement", "steel", "tmt", "concrete", "cable", "transformer", "rating", "clause",
    )

    requirements: list[dict[str, Any]] = []
    seen: set[str] = set()

    for page_num, page_text in pages:
        candidates = re.split(r"(?<=[.;])\s+|\n+", page_text)
        for cand in candidates:
            line = re.sub(r"\s+", " ", cand).strip("•- \t")
            if 35 <= len(line) <= 320 and any(term in line.lower() for term in spec_terms):
                norm_key = line.lower()
                if norm_key not in seen:
                    seen.add(norm_key)
                    requirements.append({
                        "id": len(requirements) + 1,
                        "page": page_num,
                        "text": line,
                    })
                    if len(requirements) >= 25:
                        return requirements

    return requirements


async def build_standard_clauses(
    number: str,
    title: str,
    file_bytes: bytes | None,
    filename: str | None,
) -> list[dict[str, Any]]:
    """Splits a real standard PDF/DOCX into clause chunks and computes 768-d embeddings."""
    pages = _extract_pages_from_bytes(filename or "standard.pdf", file_bytes) if file_bytes else []
    full_lines: list[tuple[int, str]] = []
    for page_num, text in pages:
        for raw_line in text.splitlines():
            clean = re.sub(r"\s+", " ", raw_line).strip()
            if clean:
                full_lines.append((page_num, clean))

    clause_pattern = re.compile(r"^(?:Clause\s+)?(\d+(?:\.\d+){0,3})\s+(.+)$", re.IGNORECASE)
    chunks: list[tuple[str, str]] = []
    current_ref: str | None = None
    current_buf: list[str] = []

    def flush_buf() -> None:
        nonlocal current_ref, current_buf
        if current_ref and current_buf:
            merged = " ".join(current_buf).strip()
            if len(merged) >= 20:
                chunks.append((f"Clause {current_ref}", merged[:1200]))
        current_ref = None
        current_buf = []

    for _, line in full_lines:
        m = clause_pattern.match(line)
        if m and len(m.group(2)) >= 4:
            flush_buf()
            current_ref = m.group(1)
            current_buf = [m.group(2)]
        elif current_ref:
            current_buf.append(line)
            if sum(len(x) for x in current_buf) > 900:
                flush_buf()

    flush_buf()

    # Fallback window chunking if PDF has no numbered clause headings
    if not chunks and full_lines:
        joined_words = " ".join(line for _, line in full_lines).split()
        step = 180
        for idx in range(0, len(joined_words), step):
            seg = " ".join(joined_words[idx : idx + 220]).strip()
            if len(seg) >= 30:
                chunks.append((f"Section {(idx // step) + 1}", seg))

    if not chunks:
        chunks.append(("Scope & Title", f"{number} - {title}"))

    texts_to_embed = [f"{number} ({title}) {ref}: {body}" for ref, body in chunks]
    embeddings = await embed_texts(texts_to_embed)

    return [
        {
            "clause_ref": ref,
            "clause_text": body,
            "embedding": emb,
        }
        for (ref, body), emb in zip(chunks, embeddings)
    ]