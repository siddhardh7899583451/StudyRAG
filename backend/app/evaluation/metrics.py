"""RAG Evaluation Metrics: Precision, Recall, Faithfulness, Relevancy, Hit Rate, MRR, nDCG, Latency."""
from __future__ import annotations

import math
import re
from typing import Dict, List, Set

TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


def _tokens(text: str) -> Set[str]:
    return {t.lower() for t in TOKEN_RE.findall(text) if len(t) > 2}


def compute_context_precision(retrieved_texts: List[str], expected_evidence: str) -> float:
    if not retrieved_texts:
        return 0.0
    ev_tokens = _tokens(expected_evidence)
    if not ev_tokens:
        return 0.0
    relevant_count = 0
    for txt in retrieved_texts:
        overlap = len(ev_tokens & _tokens(txt)) / len(ev_tokens)
        if overlap >= 0.30:
            relevant_count += 1
    return relevant_count / len(retrieved_texts)


def compute_context_recall(retrieved_texts: List[str], expected_evidence: str) -> float:
    ev_tokens = _tokens(expected_evidence)
    if not ev_tokens:
        return 0.0
    combined = set()
    for txt in retrieved_texts:
        combined |= _tokens(txt)
    return len(ev_tokens & combined) / len(ev_tokens)


def compute_hit_rate(retrieved_texts: List[str], expected_evidence: str) -> float:
    ev_tokens = _tokens(expected_evidence)
    if not ev_tokens:
        return 0.0
    for txt in retrieved_texts:
        if len(ev_tokens & _tokens(txt)) / len(ev_tokens) >= 0.35:
            return 1.0
    return 0.0


def compute_mrr(retrieved_texts: List[str], expected_evidence: str) -> float:
    ev_tokens = _tokens(expected_evidence)
    if not ev_tokens:
        return 0.0
    for rank, txt in enumerate(retrieved_texts, start=1):
        if len(ev_tokens & _tokens(txt)) / len(ev_tokens) >= 0.35:
            return 1.0 / rank
    return 0.0


def compute_ndcg(retrieved_texts: List[str], expected_evidence: str) -> float:
    ev_tokens = _tokens(expected_evidence)
    if not ev_tokens or not retrieved_texts:
        return 0.0
    rels = []
    for txt in retrieved_texts:
        overlap = len(ev_tokens & _tokens(txt)) / len(ev_tokens)
        rels.append(1.0 if overlap >= 0.35 else (0.5 if overlap >= 0.2 else 0.0))

    dcg = sum(rel / math.log2(rank + 1) for rank, rel in enumerate(rels, start=1))
    ideal = sorted(rels, reverse=True)
    idcg = sum(rel / math.log2(rank + 1) for rank, rel in enumerate(ideal, start=1))
    return (dcg / idcg) if idcg > 0 else 0.0


def compute_answer_faithfulness(answer: str, retrieved_texts: List[str]) -> float:
    ans_tokens = _tokens(answer)
    if not ans_tokens or not retrieved_texts:
        return 0.0
    ctx_tokens = set()
    for txt in retrieved_texts:
        ctx_tokens |= _tokens(txt)
    return len(ans_tokens & ctx_tokens) / len(ans_tokens)


def compute_answer_relevancy(answer: str, question: str, expected_answer: str) -> float:
    ans_tokens = _tokens(answer)
    ref_tokens = _tokens(question) | _tokens(expected_answer)
    if not ans_tokens or not ref_tokens:
        return 0.0
    return len(ans_tokens & ref_tokens) / len(ref_tokens)
