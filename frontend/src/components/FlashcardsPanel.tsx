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
  const [cardsLoading, setCardsLoading] = useState(false);
  const [reviewingId, setReviewingId] = useState<string | null>(null);
  const [exporting, setExporting] = useState<"csv" | "anki" | null>(null);
  const [exportMessage, setExportMessage] = useState("");
  const [dueOnly, setDueOnly] = useState(false);
  const [stats, setStats] = useState({ total: 0, mastered: 0, due: 0 });

  async function refreshCards() {
    setCardsLoading(true);
    try {
      const [cardList, cardStats] = await Promise.all([api.listFlashcards(dueOnly), api.flashcardStats()]);
      setCards(cardList);
      setStats(cardStats);
    } catch (error) {
      onError(error);
    } finally {
      setCardsLoading(false);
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

  async function handleExport(format: "csv" | "anki") {
    setExporting(format);
    setExportMessage("");
    try {
      if (format === "csv") {
        await api.exportFlashcards();
        setExportMessage("Flashcards CSV downloaded.");
      } else {
        await api.exportFlashcardsAnki();
        setExportMessage("Anki import file downloaded.");
      }
    } catch (error) {
      onError(error);
    } finally {
      setExporting(null);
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
        <button className="btn secondary" onClick={() => void handleExport("csv")} disabled={stats.total === 0 || exporting !== null}>
          {exporting === "csv" ? "Preparing CSV..." : "Export CSV"}
        </button>
        <button className="btn secondary" onClick={() => void handleExport("anki")} disabled={stats.total === 0 || exporting !== null}>
          {exporting === "anki" ? "Preparing Anki file..." : "Export for Anki"}
        </button>
      </div>
      {exportMessage && <p className="source-note" role="status" aria-live="polite">{exportMessage}</p>}
      <div className="card row">
        <span className="badge">Due: {stats.due}</span>
        <span className="badge">Mastered: {stats.mastered} / {stats.total}</span>
        <button className={`btn ${dueOnly ? "secondary" : ""}`} aria-pressed={!dueOnly} onClick={() => setDueOnly(false)}>All cards</button>
        <button className={`btn ${dueOnly ? "" : "secondary"}`} aria-pressed={dueOnly} onClick={() => setDueOnly(true)}>Review due</button>
      </div>
      {cardsLoading ? <div className="card empty-state" role="status">Loading {dueOnly ? "due " : ""}flashcards…</div> : cards.length === 0 ? (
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
                <button className="btn secondary" onClick={() => setFlippedId(flipped ? null : id)} disabled={reviewingId !== null}>Flip</button>
                <button className="btn" onClick={() => handleReview(id, true)} disabled={reviewingId !== null}>{reviewingId === id ? "Saving..." : "Got It"}</button>
                <button className="btn danger" onClick={() => handleReview(id, false)} disabled={reviewingId !== null}>{reviewingId === id ? "Saving..." : "Review Again"}</button>
              </div>
            </div>
          );
        })}
      </div>}
    </>
  );
}
