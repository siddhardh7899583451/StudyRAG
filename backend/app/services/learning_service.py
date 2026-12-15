"""Learning, Beginner Mode, Topic Intelligence, Quiz, Mock Exam, Flashcards, Comparison & Summary."""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional

from app.core.exceptions import ValidationError
from app.database.db import Database, new_id
from app.rag.pipeline import RAGPipeline, STOPWORDS, TOKEN_RE


SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


class LearningService:
    def __init__(self, db: Database, rag: RAGPipeline):
        self.db = db
        self.rag = rag

    def _extract_key_terms(self, texts: List[str], top_n: int = 8) -> List[str]:
        counts: Counter[str] = Counter()
        for t in texts:
            for tok in TOKEN_RE.findall(t):
                low = tok.lower()
                if len(low) >= 4 and low not in STOPWORDS and not low.isdigit():
                    counts[low] += 1
        return [w for w, _ in counts.most_common(top_n)]

    def _collect_facts(self, chunks: List[Dict[str, Any]], limit: int = 12) -> List[Dict[str, Any]]:
        facts: List[Dict[str, Any]] = []
        seen = set()
        for ch in chunks:
            meta = ch.get("metadata", {})
            fname = meta.get("filename", ch.get("filename", "Document"))
            page = meta.get("page_number", ch.get("page_number", 1))
            raw = ch.get("raw_content") or ch.get("content", "")
            for sent in SENT_SPLIT_RE.split(raw):
                s = sent.strip()
                if 45 <= len(s) <= 280 and s not in seen:
                    seen.add(s)
                    facts.append(
                        {
                            "sentence": s,
                            "filename": fname,
                            "page_number": page,
                            "document_id": ch.get("document_id") or meta.get("document_id", ""),
                            "citation": f"{fname}, Page {page}",
                        }
                    )
                if len(facts) >= limit:
                    return facts
        return facts

    # --- D. Beginner Learning Mode ---
    def explain_concept(
        self,
        topic: str,
        level: str = "beginner",
        doc_ids: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        valid_levels = {"absolute_beginner", "beginner", "intermediate", "advanced"}
        if level not in valid_levels:
            raise ValidationError(f"Invalid level '{level}'. Must be one of {sorted(valid_levels)}.")

        ret = self.rag.retrieve(topic, strategy="hybrid_rerank", top_k=5, doc_ids=doc_ids, use_compression=False)
        results = ret["results"]
        if not results:
            return {
                "topic": topic,
                "level": level,
                "insufficient_evidence": True,
                "analogy": "No supporting material found in your uploaded documents.",
                "technical_definition": "",
                "step_by_step": [],
                "practical_example": "",
                "mermaid_diagram": "",
                "terminology": [],
                "revision_points": [],
                "citations": [],
                "mode": "evidence_guard",
            }

        facts = self._collect_facts(results, limit=8)
        terms = self._extract_key_terms([r["content"] for r in results], top_n=6)
        citations = [
            {
                "index": i,
                "filename": r.get("metadata", {}).get("filename", "Document"),
                "page_number": r.get("metadata", {}).get("page_number", 1),
                "snippet": r["content"][:220],
            }
            for i, r in enumerate(results, start=1)
        ]

        analogy_map = {
            "absolute_beginner": f"Think of {topic} like organizing a library shelf so you can find the exact page you need in seconds instead of reading every book.",
            "beginner": f"At a high level, {topic} works like a structured workflow where raw inputs pass through clear rules to produce reliable outputs.",
            "intermediate": f"{topic} balances accuracy, latency, and resource constraints across distinct processing stages.",
            "advanced": f"Architecturally, {topic} optimizes representation, retrieval/computation trade-offs, and boundary conditions.",
        }

        mermaid = (
            "flowchart LR\n"
            f'    A["Input / Question"] --> B["{topic[:32]}"]\n'
            f'    B --> C["Key Concept: {terms[0] if terms else "Core"}"]\n'
            f'    C --> D["Verified Output"]'
        )

        # Try LM Studio if available; otherwise build a cited explanation directly from retrieved facts.
        sys_prompt = (
            f"You are a tutor explaining '{topic}' at the '{level}' level using ONLY the provided context. "
            "Do not add outside facts. Cite factual claims with the exact source labels provided."
        )
        context_blocks = [f"[{f['citation']}] {f['sentence']}" for f in facts]
        ctx = "\n".join(context_blocks)
        llm_resp = self.rag.llm.generate(
            sys_prompt,
            f"Context:\n{ctx}\n\nExplain {topic} for {level}.",
            results,
            context_blocks=context_blocks,
        )
        explanation_mode = llm_resp.mode
        if llm_resp.mode == "extractive_fallback" or len(llm_resp.text.strip()) < 80:
            explanation_mode = "extractive_fallback"
            summary_text = (
                f"{topic} — {level} explanation from your documents:\n\n"
                + "\n".join(f"- {f['sentence']} [{f['citation']}]" for f in facts[:4])
                + "\n\nThese are extracted statements; no additional facts have been inferred."
            )
        else:
            summary_text = llm_resp.text.strip()
            if facts and not any(f["citation"].lower() in summary_text.lower() for f in facts):
                summary_text += "\n\nEvidence from your documents:\n" + "\n".join(
                    f"- {f['sentence']} [{f['citation']}]" for f in facts[:3]
                )

        self.db.log_activity("beginner_explain", f"Generated '{level}' explanation for '{topic}'")
        return {
            "topic": topic,
            "level": level,
            "insufficient_evidence": False,
            "summary_text": summary_text,
            "analogy": (
                f"A document-grounded way to think about {topic}: {facts[0]['sentence']} [{facts[0]['citation']}]"
                if explanation_mode == "extractive_fallback" and facts
                else analogy_map[level]
            ),
            "technical_definition": facts[0]["sentence"] if facts else "",
            "step_by_step": [f"{f['sentence']} [{f['citation']}]" for f in facts[:4]],
            "practical_example": facts[-1]["sentence"] if len(facts) > 1 else (facts[0]["sentence"] if facts else ""),
            "mermaid_diagram": mermaid,
            "terminology": [{"term": t, "context": next((f["sentence"] for f in facts if t in f["sentence"].lower()), f"Key concept in {topic}")} for t in terms[:5]],
            "revision_points": [f"{f['sentence']} ({f['citation']})" for f in facts[:3]],
            "citations": citations,
            "mode": explanation_mode,
        }

    # --- E. Topic Intelligence ---
    def extract_topics(self, doc_ids: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        chunks = self.db.get_all_chunks(doc_ids=doc_ids)
        if not chunks:
            return []

        grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for ch in chunks:
            section = (ch.get("section_title") or "").strip()
            if not section:
                terms = self._extract_key_terms([ch["content"]], top_n=2)
                section = " & ".join(t.title() for t in terms) if terms else "General Concepts"
            grouped[section].append(ch)

        flashcards = self.db.list_flashcards()
        attempts = self.db.list_quiz_attempts()

        topics: List[Dict[str, Any]] = []
        for title, t_chunks in sorted(grouped.items(), key=lambda x: len(x[1]), reverse=True)[:15]:
            doc_refs = sorted({f"{c.get('filename', 'Doc')} (p.{c.get('page_number', 1)})" for c in t_chunks})
            subtopics = self._extract_key_terms([c["content"] for c in t_chunks], top_n=4)
            sample_sent = self._collect_facts(t_chunks, limit=1)
            desc = sample_sent[0]["sentence"] if sample_sent else f"Covers {', '.join(subtopics)}."

            mastered = sum(1 for fc in flashcards if title.lower() in fc["topic"].lower() and fc["review_status"] == "mastered")
            total_fc = sum(1 for fc in flashcards if title.lower() in fc["topic"].lower())
            quiz_scores = [a["score"] / max(1, a["total_questions"]) for a in attempts if title.lower() in a["topic"].lower()]
            progress = round(
                (0.5 * (mastered / max(1, total_fc)) + 0.5 * (sum(quiz_scores) / max(1, len(quiz_scores)))) * 100
                if (total_fc or quiz_scores)
                else 0.0,
                1,
            )

            topics.append(
                {
                    "topic": title,
                    "description": desc,
                    "subtopics": subtopics,
                    "document_references": doc_refs[:6],
                    "related_questions": [
                        f"What is the core principle of {title}?",
                        f"How does {subtopics[0] if subtopics else title} work in practice?",
                    ],
                    "chunk_count": len(t_chunks),
                    "progress_percent": progress,
                }
            )
        return topics

    # --- F. Quiz Generator ---
    def generate_quiz(
        self,
        topic: str,
        difficulty: str = "beginner",
        num_questions: int = 5,
        doc_ids: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        ret = self.rag.retrieve(topic, strategy="hybrid_rerank", top_k=max(6, num_questions * 2), doc_ids=doc_ids, use_compression=False)
        results = ret["results"]
        facts = self._collect_facts(results, limit=max(8, num_questions * 2))
        if not facts:
            return {"topic": topic, "difficulty": difficulty, "questions": [], "insufficient_evidence": True}

        all_terms = self._extract_key_terms([f["sentence"] for f in facts], top_n=24)
        questions: List[Dict[str, Any]] = []
        used_targets: set[str] = set()

        for fact in facts:
            if len(questions) >= num_questions:
                break
            sent = fact["sentence"]
            present_terms = [
                term for term in all_terms
                if re.search(rf"\b{re.escape(term)}\b", sent, flags=re.IGNORECASE)
                and term not in used_targets
            ]
            if not present_terms:
                continue
            target = present_terms[0]
            used_targets.add(target)

            other_terms = [term for term in all_terms if term.lower() != target.lower()]
            distractors = [
                term for term in other_terms
                if not re.search(rf"\b{re.escape(term)}\b", sent, flags=re.IGNORECASE)
            ]
            if len(distractors) < 2:
                distractors = other_terms
            distractors = list(dict.fromkeys(distractors))[:3]
            if len(distractors) < 2:
                continue

            masked = re.sub(rf"\b{re.escape(target)}\b", "______", sent, count=1, flags=re.IGNORECASE)

            choices = [target] + distractors
            shift = len(questions) % len(choices)
            choices = choices[shift:] + choices[:shift]

            questions.append(
                {
                    "id": new_id(),
                    "question": f"Which term completes this statement from {fact['citation']}? “{masked}”",
                    "choices": choices,
                    "correct_answer": target,
                    "explanation": f"Directly stated in {fact['citation']}: {sent}",
                    "source_citation": fact["citation"],
                    "difficulty": difficulty,
                }
            )

        self.db.log_activity("quiz_generated", f"Generated {len(questions)} {difficulty} MCQs on '{topic}'")
        return {"topic": topic, "difficulty": difficulty, "questions": questions, "insufficient_evidence": False}

    def submit_quiz(self, topic: str, difficulty: str, answers: List[Dict[str, str]]) -> Dict[str, Any]:
        score = sum(1 for a in answers if a.get("selected") == a.get("correct_answer"))
        attempt = self.db.save_quiz_attempt(topic, difficulty, len(answers), score, answers)
        self.db.log_activity("quiz_submitted", f"Scored {score}/{len(answers)} on '{topic}' ({difficulty})")
        return attempt

    # --- G. Mock Examination ---
    def generate_mock_exam(
        self,
        title: str,
        topic: str,
        doc_ids: Optional[List[str]] = None,
        mcq_count: int = 3,
        short_count: int = 2,
        long_count: int = 1,
    ) -> Dict[str, Any]:
        quiz = self.generate_quiz(topic, difficulty="intermediate", num_questions=mcq_count, doc_ids=doc_ids)
        ret = self.rag.retrieve(topic, strategy="hybrid_rerank", top_k=6, doc_ids=doc_ids, use_compression=False)
        facts = self._collect_facts(ret["results"], limit=8)
        if not quiz["questions"] and not facts:
            raise ValidationError("Insufficient document evidence to generate a mock examination.")

        questions: List[Dict[str, Any]] = []
        total_marks = 0

        for q in quiz["questions"][:mcq_count]:
            questions.append({**q, "type": "mcq", "marks": 2})
            total_marks += 2

        for i in range(min(short_count, len(facts))):
            f = facts[i]
            questions.append(
                {
                    "id": new_id(),
                    "type": "short_answer",
                    "marks": 5,
                    "difficulty": "intermediate",
                    "question": f"Briefly explain the concept described in {f['citation']} regarding {topic}.",
                    "model_answer": f["sentence"],
                    "source_citation": f["citation"],
                }
            )
            total_marks += 5

        if long_count > 0 and facts:
            combined_model = " ".join(f["sentence"] for f in facts[:3])
            refs = "; ".join(sorted({f["citation"] for f in facts[:3]}))
            questions.append(
                {
                    "id": new_id(),
                    "type": "long_answer",
                    "marks": 10,
                    "difficulty": "advanced",
                    "question": f"Provide a comprehensive explanation of {topic}, covering key mechanisms and trade-offs supported by your study materials.",
                    "model_answer": combined_model,
                    "source_citation": refs,
                }
            )
            total_marks += 10

        exam = self.db.save_mock_exam(
            {
                "title": title or f"Mock Exam: {topic}",
                "topic": topic,
                "total_marks": total_marks,
                "questions": questions,
            }
        )
        self.db.log_activity("mock_exam_created", f"Created '{exam['title']}' ({total_marks} marks)")
        return exam

    def grade_mock_exam(self, exam_id: str, user_answers: Dict[str, str]) -> Dict[str, Any]:
        exam = self.db.get_mock_exam(exam_id)
        if not exam:
            raise ValidationError(f"Mock exam {exam_id} not found.")

        obtained = 0
        breakdown = []
        for q in exam["questions"]:
            qid = q["id"]
            ans = (user_answers.get(qid) or "").strip()
            marks = int(q["marks"])
            earned = 0
            if q["type"] == "mcq":
                if ans == q.get("correct_answer"):
                    earned = marks
            else:
                model_terms = {t.lower() for t in TOKEN_RE.findall(q.get("model_answer", "")) if len(t) > 3 and t.lower() not in STOPWORDS}
                ans_terms = {t.lower() for t in TOKEN_RE.findall(ans)}
                overlap = len(model_terms & ans_terms) / max(1, len(model_terms))
                earned = round(marks * min(1.0, overlap * 1.6))
            obtained += earned
            breakdown.append(
                {
                    "question_id": qid,
                    "earned_marks": earned,
                    "max_marks": marks,
                    "expected": q.get("correct_answer") or q.get("model_answer"),
                    "source_citation": q.get("source_citation", ""),
                }
            )

        self.db.update_mock_exam_submission(exam_id, user_answers, obtained)
        self.db.log_activity("mock_exam_graded", f"Graded '{exam['title']}': {obtained}/{exam['total_marks']}")
        return {
            "exam_id": exam_id,
            "obtained_marks": obtained,
            "total_marks": exam["total_marks"],
            "percentage": round((obtained / max(1, exam["total_marks"])) * 100, 1),
            "breakdown": breakdown,
        }

    # --- H. Flashcards ---
    def generate_flashcards(
        self,
        topic: str,
        difficulty: str = "beginner",
        count: int = 5,
        doc_ids: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        ret = self.rag.retrieve(topic, strategy="hybrid_rerank", top_k=max(6, count * 2), doc_ids=doc_ids, use_compression=False)
        facts = self._collect_facts(ret["results"], limit=count)
        if not facts:
            return []
        cards = []
        for f in facts:
            terms = self._extract_key_terms([f["sentence"]], top_n=5)
            focus = next(
                (
                    match.group(0)
                    for term in terms
                    if (match := re.search(rf"\b{re.escape(term)}\b", f["sentence"], flags=re.IGNORECASE))
                ),
                topic,
            )
            cards.append(
                {
                    "document_id": f["document_id"],
                    "topic": topic,
                    "difficulty": difficulty,
                    "front": f"In {topic}, what does “{focus}” refer to?",
                    "back": f"{f['sentence']} [{f['citation']}]",
                    "source_citation": f["citation"],
                }
            )
        saved = self.db.save_flashcards(cards)
        self.db.log_activity("flashcards_created", f"Created {len(saved)} flashcards for '{topic}'")
        return saved

    # --- I. Document Comparison ---
    def compare_documents(self, doc_ids: List[str]) -> Dict[str, Any]:
        selected_ids = list(dict.fromkeys(doc_ids))
        if len(selected_ids) < 2:
            raise ValidationError("Select at least 2 documents to compare.")

        docs = [self.db.get_document(did) for did in selected_ids]
        if any(d is None or d["status"] != "indexed" for d in docs):
            raise ValidationError("All selected documents must exist and be indexed.")
        indexed_docs = [d for d in docs if d is not None]

        doc_terms: Dict[str, set[str]] = {}
        doc_facts: Dict[str, List[Dict[str, Any]]] = {}
        for d in indexed_docs:
            chunks = self.db.get_chunks_for_document(d["id"])
            terms = set(self._extract_key_terms([c["content"] for c in chunks], top_n=25))
            doc_terms[d["id"]] = terms
            doc_facts[d["id"]] = self._collect_facts(chunks, limit=50)

        common = sorted(set.intersection(*(doc_terms[d["id"]] for d in indexed_docs)))[:10]

        unique_topics: Dict[str, List[str]] = {}
        unique_topics_by_document = []
        differences = []
        for doc in indexed_docs:
            doc_id = doc["id"]
            others = set().union(*(doc_terms[other["id"]] for other in indexed_docs if other["id"] != doc_id))
            unique_terms = sorted(doc_terms[doc_id] - others)[:8]
            unique_key = doc["filename"]
            if unique_key in unique_topics:
                unique_key = f"{doc['filename']} [{doc_id[:8]}]"
            unique_topics[unique_key] = unique_terms
            unique_topics_by_document.append(
                {"document_id": doc_id, "filename": doc["filename"], "topics": unique_terms}
            )
            for term in unique_terms:
                match = next(
                    (fact for fact in doc_facts[doc_id] if re.search(rf"\b{re.escape(term)}\b", fact["sentence"], re.IGNORECASE)),
                    None,
                )
                if not match:
                    continue
                not_observed = [
                    {"document_id": other["id"], "filename": other["filename"]}
                    for other in indexed_docs
                    if other["id"] != doc_id
                ]
                differences.append(
                    {
                        "concept": term,
                        "present_in": [{
                            "document_id": doc_id,
                            "filename": doc["filename"],
                            "statement": match["sentence"],
                            "citation": match["citation"],
                        }],
                        "not_observed_in": not_observed,
                    }
                )

        similarities = []
        for term in common:
            evidence = []
            for doc in indexed_docs:
                match = next(
                    (fact for fact in doc_facts[doc["id"]] if re.search(rf"\b{re.escape(term)}\b", fact["sentence"], re.IGNORECASE)),
                    None,
                )
                if match:
                    evidence.append(
                        {
                            "document_id": doc["id"],
                            "filename": doc["filename"],
                            "statement": match["sentence"],
                            "citation": match["citation"],
                        }
                    )
            if len(evidence) == len(indexed_docs):
                similarities.append({"concept": term, "evidence": evidence})

        different_explanations = [
            {"concept": item["concept"], "perspectives": item["evidence"]}
            for item in similarities
            if len({evidence["statement"].casefold() for evidence in item["evidence"]}) > 1
        ][:4]

        return {
            "documents": [d["filename"] for d in indexed_docs],
            "document_details": [{"document_id": d["id"], "filename": d["filename"]} for d in indexed_docs],
            "common_concepts": common,
            "unique_or_missing_topics": unique_topics,
            "unique_topics_by_document": unique_topics_by_document,
            "similarities": similarities,
            "differences": differences,
            "different_explanations": different_explanations,
            "conflicts_detected": [],
            "note": (
                "Similarities and coverage differences are based on extracted keywords and cited sentences. "
                "A concept not observed in a document is not proof that the document contains no related material; "
                "this comparison does not automatically determine contradictions."
            ),
        }

    # --- Document Summarization ---
    def summarize_document(self, doc_id: str) -> Dict[str, Any]:
        doc = self.db.get_document(doc_id)
        if not doc:
            raise ValidationError(f"Document {doc_id} not found.")
        chunks = self.db.get_chunks_for_document(doc_id)
        facts = self._collect_facts(chunks, limit=6)
        terms = self._extract_key_terms([c["content"] for c in chunks], top_n=8)
        return {
            "document_id": doc_id,
            "filename": doc["filename"],
            "page_count": doc["page_count"],
            "key_topics": terms,
            "summary_points": [{"point": f["sentence"], "citation": f["citation"]} for f in facts],
        }
