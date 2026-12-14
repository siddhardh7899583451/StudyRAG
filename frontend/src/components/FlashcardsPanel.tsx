import { useEffect, useState } from "react";
import { api } from "../services/api";

interface FlashcardsPanelProps {
  active: boolean;
  difficulty: string;
  onError: (error: unknown) => void;
  topic: string;
  onTopicChange: (topic: string) => void;
}

export default function FlashcardsPanel({
  active,
  difficulty,
  onError,
  topic,
  onTopicChange,
}: FlashcardsPanelProps) {
  const [cards, setCards] = useState<Array<Record<string, unknown>>>([]);
  const [flippedId, setFlippedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function refreshCards() {
    try {
      setCards(await api.listFlashcards());
    } catch (error) {
      onError(error);
    }
  }

  useEffect(() => {
    if (active) void refreshCards();
  }, [active]);

  async function handleGenerate() {
    setLoading(true);
    try {
      await api.generateFlashcards(topic, difficulty, 4);
      await refreshCards();
    } catch (error) {
      onError(error);
    } finally {
      setLoading(false);
    }
  }

  async function handleReview(id: string, correct: boolean) {
    try {
      await api.reviewFlashcard(id, correct);
      await refreshCards();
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
      </div>
      <div className="grid-2">
        {cards.map((card) => {
          const id = String(card.id);
          const flipped = flippedId === id;
          return (
            <div className="card" key={id}>
              <span className="badge">{String(card.review_status)}</span>
              <p><strong>{flipped ? "Answer:" : "Question:"}</strong> {flipped ? String(card.back) : String(card.front)}</p>
              <p style={{ fontSize: "0.78rem", color: "var(--muted)" }}>Source: {String(card.source_citation)}</p>
              <div className="row">
                <button className="btn secondary" onClick={() => setFlippedId(flipped ? null : id)}>Flip</button>
                <button className="btn" onClick={() => handleReview(id, true)}>Got It</button>
                <button className="btn danger" onClick={() => handleReview(id, false)}>Review Again</button>
              </div>
            </div>
          );
        })}
      </div>
    </>
  );
}
