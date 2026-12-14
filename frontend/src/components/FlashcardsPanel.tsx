import { useEffect, useState } from "react";
import { api } from "../services/api";

interface FlashcardsPanelProps {
  active: boolean;
  difficulty: string;
  onError: (error: unknown) => void;
  onRefresh: () => Promise<void>;
  topic: string;
  onTopicChange: (topic: string) => void;
}

export default function FlashcardsPanel({
  active,
  difficulty,
  onError,
  onRefresh,
  topic,
  onTopicChange,
}: FlashcardsPanelProps) {
  const [cards, setCards] = useState<Array<Record<string, unknown>>>([]);
  const [flippedId, setFlippedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [reviewingId, setReviewingId] = useState<string | null>(null);
  const [dueOnly, setDueOnly] = useState(false);
  const [stats, setStats] = useState({ total: 0, mastered: 0, due: 0 });

  async function refreshCards() {
    try {
      const [cardList, cardStats] = await Promise.all([api.listFlashcards(dueOnly), api.flashcardStats()]);
      setCards(cardList);
      setStats(cardStats);
    } catch (error) {
      onError(error);
    }
  }

  useEffect(() => {
    if (active) void refreshCards();
  }, [active, dueOnly]);

  async function handleGenerate() {
    setLoading(true);
    try {
      await api.generateFlashcards(topic, difficulty, 4);
      await refreshCards();
      await onRefresh();
    } catch (error) {
      onError(error);
    } finally {
      setLoading(false);
    }
  }

  async function handleReview(id: string, correct: boolean) {
    setReviewingId(id);
    try {
      await api.reviewFlashcard(id, correct);
      await refreshCards();
      await onRefresh();
    } catch (error) {
      onError(error);
    } finally {
      setReviewingId(null);
    }
  }

  async function handleExport() {
    try {
      await api.exportFlashcards();
    } catch (error) {
      onError(error);
    }
  }

  async function handleExportAnki() {
    try {
      await api.exportFlashcardsAnki();
    } catch (error) {
      onError(error);
    }
  }

  return (
    <>
      <h2>Flashcards</h2>
      <div className="card row">
        <input value={topic} onChange={(event) => onTopicChange(event.target.value)} />
        <button className="btn" onClick={handleGenerate} disabled={loading || !topic.trim()}>
          {loading ? "Generating..." : "Generate Flashcards"}
        </button>
        <button className="btn secondary" onClick={handleExport} disabled={stats.total === 0}>Export CSV</button>
        <button className="btn secondary" onClick={handleExportAnki} disabled={stats.total === 0}>Export for Anki</button>
      </div>
      <div className="card row">
        <span className="badge">Due: {stats.due}</span>
        <span className="badge">Mastered: {stats.mastered} / {stats.total}</span>
        <button className={`btn ${dueOnly ? "secondary" : ""}`} onClick={() => setDueOnly(false)}>All cards</button>
        <button className={`btn ${dueOnly ? "" : "secondary"}`} onClick={() => setDueOnly(true)}>Review due</button>
      </div>
      {cards.length === 0 ? (
        <div className="card empty-state">
          <h3>{dueOnly ? "You’re all caught up" : "No flashcards yet"}</h3>
          <p>{dueOnly ? "There are no cards due for review right now." : "Generate cards from indexed study documents to begin reviewing."}</p>
        </div>
      ) : <div className="grid-2">
        {cards.map((card) => {
          const id = String(card.id);
          const flipped = flippedId === id;
          return (
            <div className="card" key={id}>
              <span className="badge">{String(card.review_status)}</span>
              <p><strong>{flipped ? "Answer:" : "Question:"}</strong> {flipped ? String(card.back) : String(card.front)}</p>
              <p style={{ fontSize: "0.78rem", color: "var(--muted)" }}>Source: {String(card.source_citation)}</p>
              <p style={{ fontSize: "0.78rem", color: "var(--muted)" }}>
                {Number(card.interval_days)} day interval · ease {Number(card.ease_factor).toFixed(2)} · next review {new Date(String(card.next_review_at)).toLocaleDateString()}
              </p>
              <div className="row">
                <button className="btn secondary" onClick={() => setFlippedId(flipped ? null : id)}>Flip</button>
                <button className="btn" onClick={() => handleReview(id, true)} disabled={reviewingId === id}>{reviewingId === id ? "Saving..." : "Got It"}</button>
                <button className="btn danger" onClick={() => handleReview(id, false)} disabled={reviewingId === id}>Review Again</button>
              </div>
            </div>
          );
        })}
      </div>}
    </>
  );
}
