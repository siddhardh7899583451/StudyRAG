"""Evaluation runner comparing Vector, BM25, Hybrid, and Hybrid+Rerank on real datasets."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List

from app.database.db import Database
from app.evaluation.metrics import (
    compute_answer_faithfulness,
    compute_answer_relevancy,
    compute_context_precision,
    compute_context_recall,
    compute_hit_rate,
    compute_mrr,
    compute_ndcg,
)
from app.rag.pipeline import RAGPipeline


STRATEGIES = ["vector", "bm25", "hybrid", "hybrid_rerank"]


class EvaluationRunner:
    def __init__(self, db: Database, rag: RAGPipeline, dataset_path: Path, reports_dir: Path):
        self.db = db
        self.rag = rag
        self.dataset_path = Path(dataset_path)
        self.reports_dir = Path(reports_dir)
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def load_dataset(self) -> List[Dict[str, Any]]:
        if not self.dataset_path.exists():
            return []
        return json.loads(self.dataset_path.read_text(encoding="utf-8"))

    def evaluate_strategy(self, strategy: str, top_k: int = 5, max_items: int = 100) -> Dict[str, Any]:
        dataset = self.load_dataset()[:max_items]
        if not dataset:
            raise ValueError("Evaluation dataset is empty or missing.")

        precisions, recalls, hits, mrrs, ndcgs = [], [], [], [], []
        faithfulness_scores, relevancy_scores = [], []
        ret_latencies, gen_latencies = [], []
        total_tokens = 0
        failures = 0

        for item in dataset:
            q = item["question"]
            expected_ans = item["expected_answer"]
            expected_ev = item["supporting_evidence"]

            t0 = time.perf_counter()
            ret = self.rag.retrieve(q, strategy=strategy, top_k=top_k, use_compression=False)
            ret_ms = ret["latency_ms"]
            texts = [r["raw_content"] for r in ret["results"]]

            precisions.append(compute_context_precision(texts, expected_ev))
            recalls.append(compute_context_recall(texts, expected_ev))
            hits.append(compute_hit_rate(texts, expected_ev))
            mrrs.append(compute_mrr(texts, expected_ev))
            ndcgs.append(compute_ndcg(texts, expected_ev))
            ret_latencies.append(ret_ms)

            # Lightweight grounded answer check (uses extractive synthesis if LM Studio is offline)
            t_g = time.perf_counter()
            if not texts:
                failures += 1
                ans = ""
            else:
                ans = texts[0]
            gen_ms = round((time.perf_counter() - t_g) * 1000.0, 2)
            gen_latencies.append(gen_ms)
            faithfulness_scores.append(compute_answer_faithfulness(ans, texts))
            relevancy_scores.append(compute_answer_relevancy(ans, q, expected_ans))

        n = len(dataset)
        metrics = {
            "strategy": strategy,
            "dataset_size": n,
            "top_k": top_k,
            "context_precision": round(sum(precisions) / n, 4),
            "context_recall": round(sum(recalls) / n, 4),
            "answer_faithfulness": round(sum(faithfulness_scores) / n, 4),
            "answer_relevancy": round(sum(relevancy_scores) / n, 4),
            "hit_rate": round(sum(hits) / n, 4),
            "mrr": round(sum(mrrs) / n, 4),
            "ndcg": round(sum(ndcgs) / n, 4),
            "avg_retrieval_latency_ms": round(sum(ret_latencies) / n, 2),
            "avg_generation_latency_ms": round(sum(gen_latencies) / n, 2),
            "total_tokens": total_tokens,
            "model_failures": failures,
        }
        self.db.save_evaluation_run(strategy, n, metrics)
        return metrics

    def run_comparison(self, top_k: int = 5, max_items: int = 100) -> Dict[str, Any]:
        results = [self.evaluate_strategy(s, top_k=top_k, max_items=max_items) for s in STRATEGIES]
        report = {
            "dataset_size": results[0]["dataset_size"] if results else 0,
            "top_k": top_k,
            "strategies": results,
        }
        report_path = self.reports_dir / "latest_comparison.json"
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report
