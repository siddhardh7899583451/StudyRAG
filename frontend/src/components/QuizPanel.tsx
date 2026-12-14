import { useState } from "react";
import { api } from "../services/api";

interface QuizPanelProps {
  difficulty: string;
  onDifficultyChange: (difficulty: string) => void;
  onError: (error: unknown) => void;
  onRefresh: () => Promise<void>;
  topic: string;
  onTopicChange: (topic: string) => void;
}

export default function QuizPanel({
  difficulty,
  onDifficultyChange,
  onError,
  onRefresh,
  topic,
  onTopicChange,
}: QuizPanelProps) {
  const [quizData, setQuizData] = useState<Record<string, unknown> | null>(null);
  const [quizAnswers, setQuizAnswers] = useState<Record<string, string>>({});
  const [quizScore, setQuizScore] = useState<Record<string, unknown> | null>(null);
  const [examData, setExamData] = useState<Record<string, unknown> | null>(null);
  const [examAnswers, setExamAnswers] = useState<Record<string, string>>({});
  const [examGrade, setExamGrade] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleGenerateQuiz() {
    setLoading(true);
    setQuizScore(null);
    setQuizAnswers({});
    try {
      setQuizData(await api.generateQuiz(topic, difficulty, 4));
    } catch (error) {
      onError(error);
    } finally {
      setLoading(false);
    }
  }

  async function handleGenerateExam() {
    setLoading(true);
    setExamGrade(null);
    setExamAnswers({});
    try {
      setExamData(await api.generateExam(`Mock Exam: ${topic}`, topic));
    } catch (error) {
      onError(error);
    } finally {
      setLoading(false);
    }
  }

  async function handleSubmitQuiz() {
    if (!quizData || !Array.isArray(quizData.questions)) return;
    setLoading(true);
    try {
      const answers = (quizData.questions as Array<Record<string, unknown>>).map((question) => ({
        selected: quizAnswers[String(question.id)] || "",
        correct_answer: String(question.correct_answer),
      }));
      setQuizScore(await api.submitQuiz(topic, difficulty, answers));
      await onRefresh();
    } catch (error) {
      onError(error);
    } finally {
      setLoading(false);
    }
  }

  async function handleSubmitExam() {
    if (!examData) return;
    setLoading(true);
    try {
      setExamGrade(await api.submitExam(String(examData.id), examAnswers));
      await onRefresh();
    } catch (error) {
      onError(error);
    } finally {
      setLoading(false);
    }
  }

  async function handleExportQuizHistory() {
    try {
      await api.exportQuizHistory();
    } catch (error) {
      onError(error);
    }
  }

  async function handleExportExam() {
    if (!examData) return;
    try {
      await api.exportExamResults(String(examData.id));
    } catch (error) {
      onError(error);
    }
  }

  return (
    <>
      <h2>Quiz Generator & Mock Examination</h2>
      <div className="card row">
        <input value={topic} onChange={(event) => onTopicChange(event.target.value)} />
        <select value={difficulty} onChange={(event) => onDifficultyChange(event.target.value)}>
          <option value="absolute_beginner">Absolute Beginner</option>
          <option value="beginner">Beginner</option>
          <option value="intermediate">Intermediate</option>
          <option value="advanced">Advanced</option>
        </select>
        <button className="btn" onClick={handleGenerateQuiz} disabled={loading || !topic.trim()}>Generate MCQ Quiz</button>
        <button className="btn secondary" onClick={handleGenerateExam} disabled={loading || !topic.trim()}>Generate Mock Exam</button>
        <button className="btn secondary" onClick={handleExportQuizHistory}>Export quiz results</button>
      </div>
      {!quizData && !examData && !loading && <div className="card empty-state"><h3>Ready when you are</h3><p>Generate a quiz or mock exam from evidence in your indexed study documents.</p></div>}
      {quizData && Array.isArray(quizData.questions) && quizData.questions.length > 0 && (
        <div className="card">
          <h3>MCQ Quiz</h3>
          {(quizData.questions as Array<Record<string, unknown>>).map((question, index) => (
            <div key={String(question.id)} style={{ marginBottom: 14 }}>
              <p><strong>Q{index + 1}. {String(question.question)}</strong> <span className="badge">{String(question.source_citation)}</span></p>
              {(question.choices as string[]).map((choice) => (
                <label key={choice} style={{ display: "block", marginBottom: 4 }}>
                  <input
                    type="radio"
                    style={{ width: "auto", marginRight: 8 }}
                    name={String(question.id)}
                    checked={quizAnswers[String(question.id)] === choice}
                    onChange={() => setQuizAnswers({ ...quizAnswers, [String(question.id)]: choice })}
                  />
                  {choice}
                </label>
              ))}
            </div>
          ))}
          <button className="btn" onClick={handleSubmitQuiz} disabled={loading}>Submit Quiz</button>
          {quizScore && <p className="alert">Score: {String(quizScore.score)} / {String(quizScore.total_questions)}</p>}
        </div>
      )}
      {quizData && Array.isArray(quizData.questions) && quizData.questions.length === 0 && (
        <div className="card empty-state"><h3>Not enough evidence for quiz questions</h3><p>Try another topic or add study materials that cover this subject.</p></div>
      )}
      {examData && Array.isArray(examData.questions) && (
        <div className="card">
          <h3>{String(examData.title)} (Total: {String(examData.total_marks)} marks)</h3>
          {(examData.questions as Array<Record<string, unknown>>).map((question, index) => (
            <div key={String(question.id)} style={{ marginBottom: 12 }}>
              <p><strong>Q{index + 1} [{String(question.marks)}m]:</strong> {String(question.question)}</p>
              <input
                value={examAnswers[String(question.id)] || ""}
                onChange={(event) => setExamAnswers({ ...examAnswers, [String(question.id)]: event.target.value })}
                placeholder="Your answer..."
              />
            </div>
          ))}
          <button className="btn" onClick={handleSubmitExam} disabled={loading}>Submit Mock Exam</button>
          {examGrade && <p className="alert">Result: {String(examGrade.obtained_marks)} / {String(examGrade.total_marks)} ({String(examGrade.percentage)}%)</p>}
          {examGrade && <button className="btn secondary" onClick={handleExportExam}>Export exam results</button>}
        </div>
      )}
    </>
  );
}
