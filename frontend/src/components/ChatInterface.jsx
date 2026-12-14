import React, { useState } from 'react';
import { Send, Sparkles, AlertCircle, RotateCcw } from 'lucide-react';
import AnalysisResult from './AnalysisResult';

/**
 * Natural-language question bar, dataset-aware suggestions, and result thread.
 */
export default function ChatInterface({
  dataset,
  suggestedQuestions,
  results,
  onAsk,
  onClearThread,
  isAsking,
  errorMessage,
}) {
  const [question, setQuestion] = useState('');

  function handleSubmit(event) {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || isAsking) return;
    onAsk(trimmed);
    setQuestion('');
  }

  function handleSuggestionClick(promptText) {
    if (isAsking) return;
    onAsk(promptText);
  }

  return (
    <div className="analysis-stack">
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Ask Questions in Natural Language</h2>
            <p className="card-subtitle">
              Ask about {dataset?.file_name || 'your dataset'} — supports follow-up questions
              like &ldquo;What about its monthly trend?&rdquo;
            </p>
          </div>
          {results.length > 0 && (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={onClearThread}
              title="Clear displayed results (saved records remain in History)"
            >
              <RotateCcw size={13} />
              Clear View
            </button>
          )}
        </div>

        {suggestedQuestions.length > 0 && (
          <div style={{ marginBottom: '12px' }}>
            <div className="section-label" style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
              <Sparkles size={13} color="var(--accent)" />
              <span>Suggested Questions for This Dataset</span>
            </div>
            <div className="suggestion-row">
              {suggestedQuestions.map((item, idx) => (
                <button
                  key={idx}
                  type="button"
                  className="suggestion-pill"
                  onClick={() => handleSuggestionClick(item)}
                  disabled={isAsking}
                >
                  {item}
                </button>
              ))}
            </div>
          </div>
        )}

        <form className="question-form" onSubmit={handleSubmit}>
          <input
            type="text"
            className="question-input"
            placeholder="e.g., Which product generated the highest revenue?"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            disabled={isAsking}
          />
          <button
            type="submit"
            className="btn btn-primary"
            disabled={isAsking || !question.trim()}
          >
            <Send size={15} />
            {isAsking ? 'Analyzing...' : 'Analyze'}
          </button>
        </form>

        {errorMessage && (
          <div className="alert alert-error" style={{ marginTop: '12px' }}>
            <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '1px' }} />
            <span>{errorMessage}</span>
          </div>
        )}
      </div>

      {results.length > 0 ? (
        <div className="analysis-stack">
          {results.map((item, idx) => (
            <AnalysisResult key={item.history_id || idx} result={item} />
          ))}
        </div>
      ) : (
        <div className="card empty-state">
          <h3>Ready to analyze {dataset?.file_name}</h3>
          <p>
            Pick a suggested question above or type your own question. Gemini creates an analysis
            plan and Python Pandas computes the exact numbers.
          </p>
        </div>
      )}
    </div>
  );
}
