"""Conversation history service with controlled context window management."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.core.exceptions import NotFoundError
from app.database.db import Database


class ConversationService:
    def __init__(self, db: Database, max_turns: int = 6, max_context_chars: int = 4500):
        self.db = db
        self.max_turns = max_turns
        self.max_context_chars = max_context_chars

    def create(self, title: str = "New Study Session", selected_doc_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        return self.db.create_conversation(title=title.strip() or "New Study Session", selected_doc_ids=selected_doc_ids)

    def list_all(self) -> List[Dict[str, Any]]:
        return self.db.list_conversations()

    def get(self, conversation_id: str) -> Dict[str, Any]:
        conv = self.db.get_conversation(conversation_id)
        if not conv:
            raise NotFoundError(f"Conversation {conversation_id} not found.")
        return conv

    def update_docs(self, conversation_id: str, doc_ids: List[str]) -> Dict[str, Any]:
        self.get(conversation_id)
        self.db.update_conversation_docs(conversation_id, doc_ids)
        return self.get(conversation_id)

    def clear(self, conversation_id: str) -> Dict[str, Any]:
        self.get(conversation_id)
        self.db.clear_conversation(conversation_id)
        return self.get(conversation_id)

    def delete(self, conversation_id: str) -> bool:
        self.get(conversation_id)
        return self.db.delete_conversation(conversation_id)

    def get_controlled_history(self, conversation_id: str) -> List[Dict[str, str]]:
        """Return bounded recent messages within turn and character budgets."""
        conv = self.get(conversation_id)
        msgs = conv.get("messages", [])
        recent = msgs[-(self.max_turns * 2) :]
        selected: List[Dict[str, str]] = []
        total_chars = 0
        for m in reversed(recent):
            text = m["content"][:800]
            if total_chars + len(text) > self.max_context_chars:
                break
            selected.append({"role": m["role"], "content": text})
            total_chars += len(text)
        selected.reverse()
        return selected

    def add_exchange(
        self,
        conversation_id: str,
        user_query: str,
        assistant_answer: str,
        citations: List[Dict[str, Any]],
        mode: str = "rag",
    ) -> Dict[str, Any]:
        self.db.add_message(conversation_id, "user", user_query, citations=[], mode=mode)
        return self.db.add_message(conversation_id, "assistant", assistant_answer, citations=citations, mode=mode)
