"""Recursive, semantic, and parent-child chunking strategies."""
from __future__ import annotations

import re
import uuid
from typing import Any, Callable, Dict, List, Optional

import numpy as np

from app.ingestion.extractors import ExtractedPage


SEPARATORS = ["\n\n", "\n", ". ", "; ", " ", ""]


def recursive_split_text(text: str, chunk_size: int = 600, chunk_overlap: int = 100) -> List[str]:
    """Recursively split text respecting paragraph and sentence boundaries."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: List[str] = []
    _split_recursive(cleaned, SEPARATORS, chunk_size, chunks)

    if chunk_overlap <= 0 or len(chunks) <= 1:
        return chunks

    overlapped: List[str] = []
    for idx, ch in enumerate(chunks):
        if idx == 0:
            overlapped.append(ch)
        else:
            prev_tail = chunks[idx - 1][-chunk_overlap:].strip()
            combined = f"{prev_tail} {ch}".strip() if prev_tail else ch
            overlapped.append(combined)
    return overlapped


def _split_recursive(text: str, separators: List[str], chunk_size: int, out: List[str]) -> None:
    if len(text) <= chunk_size:
        if text.strip():
            out.append(text.strip())
        return

    sep = separators[0] if separators else ""
    next_seps = separators[1:] if len(separators) > 1 else []

    if sep == "":
        for i in range(0, len(text), chunk_size):
            part = text[i : i + chunk_size].strip()
            if part:
                out.append(part)
        return

    parts = text.split(sep)
    if len(parts) == 1:
        _split_recursive(text, next_seps, chunk_size, out)
        return

    current = ""
    for part in parts:
        piece = part.strip()
        if not piece:
            continue
        candidate = f"{current}{sep}{piece}" if current else piece
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                out.append(current.strip())
            if len(piece) > chunk_size:
                _split_recursive(piece, next_seps, chunk_size, out)
                current = ""
            else:
                current = piece
    if current:
        out.append(current.strip())


def semantic_split_text(
    text: str,
    embed_fn: Callable[[List[str]], np.ndarray],
    similarity_threshold: float = 0.35,
    max_chunk_chars: int = 800,
) -> List[str]:
    """Split text at semantic topic boundaries using sentence embedding cosine similarity."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
    if len(sentences) <= 2:
        return recursive_split_text(text, chunk_size=max_chunk_chars, chunk_overlap=50)

    embs = embed_fn(sentences)
    chunks: List[str] = []
    current_group = [sentences[0]]
    current_len = len(sentences[0])

    for i in range(1, len(sentences)):
        sim = float(np.dot(embs[i - 1], embs[i]))
        if (sim < similarity_threshold and current_len > 180) or (current_len + len(sentences[i]) > max_chunk_chars):
            chunks.append(" ".join(current_group))
            current_group = [sentences[i]]
            current_len = len(sentences[i])
        else:
            current_group.append(sentences[i])
            current_len += len(sentences[i]) + 1

    if current_group:
        chunks.append(" ".join(current_group))
    return chunks


def build_document_chunks(
    document_id: str,
    filename: str,
    pages: List[ExtractedPage],
    *,
    chunk_size: int = 600,
    chunk_overlap: int = 100,
    parent_chunk_size: int = 1200,
    child_chunk_size: int = 300,
    strategy: str = "recursive",
    embed_fn: Optional[Callable[[List[str]], np.ndarray]] = None,
) -> List[Dict[str, Any]]:
    """Create indexed chunks (with optional parent-child linkage and metadata)."""
    all_chunks: List[Dict[str, Any]] = []
    idx = 0

    for page in pages:
        if strategy == "semantic" and embed_fn is not None:
            raw_chunks = semantic_split_text(page.text, embed_fn, max_chunk_chars=chunk_size)
        elif strategy == "parent_child":
            parents = recursive_split_text(page.text, chunk_size=parent_chunk_size, chunk_overlap=100)
            for p_text in parents:
                parent_id = str(uuid.uuid4())
                children = recursive_split_text(p_text, chunk_size=child_chunk_size, chunk_overlap=40)
                for c_text in children:
                    all_chunks.append(
                        {
                            "id": str(uuid.uuid4()),
                            "document_id": document_id,
                            "parent_id": parent_id,
                            "chunk_index": idx,
                            "page_number": page.page_number,
                            "section_title": page.section_title,
                            "content": c_text,
                            "metadata": {
                                "filename": filename,
                                "page_number": page.page_number,
                                "section_title": page.section_title,
                                "parent_content": p_text,
                            },
                        }
                    )
                    idx += 1
            continue
        else:
            raw_chunks = recursive_split_text(page.text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)

        for text in raw_chunks:
            all_chunks.append(
                {
                    "id": str(uuid.uuid4()),
                    "document_id": document_id,
                    "parent_id": None,
                    "chunk_index": idx,
                    "page_number": page.page_number,
                    "section_title": page.section_title,
                    "content": text,
                    "metadata": {
                        "filename": filename,
                        "page_number": page.page_number,
                        "section_title": page.section_title,
                    },
                }
            )
            idx += 1

    return all_chunks
