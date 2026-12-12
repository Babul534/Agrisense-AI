/**
 * src/components/trace/QAChatBox.tsx
 *
 * Section 4.7 — Conversational Q&A interface attached to a DecisionTrace view.
 *
 * Calls POST /qa/ask with decision_id + user question; maintains session_id for
 * multi-turn conversation history. Renders the full message thread with role-
 * differentiated bubbles, loading state, error handling, and suggested starter
 * questions tuned to the current DecisionRecord.
 *
 * Design goals:
 *   - Visually premium: dark glassmorphism panel with gradient header
 *   - Answers grounded in real decision data, not generic advice
 *   - Clear empty / loading / error states
 *   - Scrollable thread that auto-scrolls to newest message
 *   - Quick-prompt chips for common "why" questions
 */

import { useEffect, useRef, useState } from 'react';
import type { FormEvent, KeyboardEvent } from 'react';
import { askQuestion } from '../../api/qa';
import type { AskQuestionRequest, Message } from '../../types';

// ── types ─────────────────────────────────────────────────────────────────────

interface QAChatBoxProps {
  /** Decision ID this chat is scoped to */
  decisionId: string;
  /**
   * Optional conflict type from the arbitration log — used to generate
   * context-aware suggested questions.
   */
  conflictType?: string | null;
  /**
   * Optional primary action from soil agent — used for suggested questions.
   */
  primaryAction?: string | null;
}

// ── sub-components ────────────────────────────────────────────────────────────

function TypingDots() {
  return (
    <span className="qa-typing-dots" aria-label="Thinking…">
      <span />
      <span />
      <span />
    </span>
  );
}

interface MessageBubbleProps {
  msg: Message;
  isLatest: boolean;
}

function MessageBubble({ msg, isLatest }: MessageBubbleProps) {
  const isUser = msg.role === 'user';
  const time = (() => {
    try {
      return new Date(msg.timestamp).toLocaleTimeString('en-IN', {
        hour: '2-digit',
        minute: '2-digit',
        timeZone: 'Asia/Kolkata',
      });
    } catch {
      return '';
    }
  })();

  return (
    <div
      className={`qa-bubble qa-bubble--${isUser ? 'user' : 'assistant'}${isLatest ? ' qa-bubble--latest' : ''}`}
    >
      <div className="qa-bubble__meta">
        <span className="qa-bubble__role">
          {isUser ? '🧑‍🌾 You' : '🤖 AgriSense AI'}
        </span>
        <span className="qa-bubble__time">{time}</span>
      </div>
      <div className="qa-bubble__content">{msg.content}</div>
    </div>
  );
}

// ── suggested questions ───────────────────────────────────────────────────────

function buildSuggestedQuestions(
  conflictType: string | null | undefined,
  primaryAction: string | null | undefined,
): string[] {
  const base: string[] = [
    'Why did you prioritize irrigation over fertilizer?',
    'What was the confidence level for this decision?',
    'Which agent had the most influence on the final recommendation?',
    'What would change if soil moisture was higher?',
  ];

  const specific: string[] = [];

  if (conflictType === 'irrigation_vs_rain') {
    specific.push(
      "Why did you override the soil agent's irrigation recommendation?",
      'How much rain is needed to satisfy the soil moisture deficit?',
      'What is the risk of waterlogging if I irrigate anyway?',
    );
  } else if (conflictType === 'fertilizer_vs_price_dip') {
    specific.push(
      'Why did you recommend fertilizer despite the market price drop?',
      'How does the current mandi price affect the recommendation?',
    );
  } else if (conflictType === 'resource_competition') {
    specific.push(
      'Why did the crop-loss concern take priority over the market signal?',
      'What is the Tier 1 vs Tier 2 distinction in this conflict?',
    );
  }

  if (primaryAction === 'irrigate' || primaryAction === 'both') {
    specific.push('How much water exactly should I apply, and when?');
  }
  if (primaryAction === 'fertilise' || primaryAction === 'both') {
    specific.push('What fertilizer dose is recommended and at what stage?');
  }

  // Return specific ones first, then fill from base, limit to 4
  return [...specific, ...base].slice(0, 4);
}

// ── main component ────────────────────────────────────────────────────────────

export function QAChatBox({ decisionId, conflictType, primaryAction }: QAChatBoxProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hasStarted, setHasStarted] = useState(false);

  const threadRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const suggestedQuestions = buildSuggestedQuestions(conflictType, primaryAction);

  // Auto-scroll to bottom whenever messages update
  useEffect(() => {
    if (threadRef.current) {
      threadRef.current.scrollTop = threadRef.current.scrollHeight;
    }
  }, [messages, sending]);

  async function sendMessage(question: string) {
    const trimmed = question.trim();
    if (!trimmed || sending) return;

    setHasStarted(true);
    setError(null);
    setSending(true);

    // Optimistically show user message immediately
    const optimisticUser: Message = {
      role: 'user',
      content: trimmed,
      timestamp: new Date().toISOString(),
    };
    setMessages(prev => [...prev, optimisticUser]);
    setInput('');

    const payload: AskQuestionRequest = {
      decision_id: decisionId,
      question: trimmed,
      session_id: sessionId ?? null,
    };

    try {
      const resp = await askQuestion(payload);
      // Replace with the authoritative message list from the backend
      setMessages(resp.messages);
      setSessionId(resp.session_id);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      setError(`Failed to get answer: ${msg}`);
      // Remove the optimistic user message on failure
      setMessages(prev => prev.filter(m => m !== optimisticUser));
    } finally {
      setSending(false);
      inputRef.current?.focus();
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    sendMessage(input);
  }

  function handleKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    // Ctrl+Enter or Cmd+Enter to send (Enter alone = newline)
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      sendMessage(input);
    }
  }

  function handleSuggest(q: string) {
    sendMessage(q);
  }

  return (
    <div className="qa-chatbox">
      {/* ── header ── */}
      <div className="qa-chatbox__header">
        <div className="qa-chatbox__header-left">
          <span className="qa-chatbox__icon">💬</span>
          <div>
            <h3 className="qa-chatbox__title">Ask the Decision Explainer</h3>
            <p className="qa-chatbox__subtitle">
              Section 4.7 · Scoped to this decision record
            </p>
          </div>
        </div>
        {sessionId && (
          <span className="qa-session-badge" title={`Session: ${sessionId}`}>
            🔗 Active session
          </span>
        )}
      </div>

      {/* ── scope notice ── */}
      <div className="qa-scope-notice">
        <span className="qa-scope-notice__icon">🔒</span>
        <span>
          This AI is strictly scoped to explain <em>this</em> decision's reasoning,
          data, and conflict resolutions — not open-domain farming advice.
        </span>
      </div>

      {/* ── message thread ── */}
      <div className="qa-thread" ref={threadRef} role="log" aria-live="polite">
        {!hasStarted && messages.length === 0 && (
          <div className="qa-empty">
            <p className="qa-empty__title">Ask a follow-up question</p>
            <p className="qa-empty__sub">
              Try one of these or type your own:
            </p>
          </div>
        )}

        {messages.map((msg, idx) => (
          <MessageBubble
            key={`${msg.role}-${idx}`}
            msg={msg}
            isLatest={idx === messages.length - 1}
          />
        ))}

        {sending && (
          <div className="qa-bubble qa-bubble--assistant qa-bubble--thinking">
            <div className="qa-bubble__meta">
              <span className="qa-bubble__role">🤖 AgriSense AI</span>
            </div>
            <div className="qa-bubble__content">
              <TypingDots />
              <span className="qa-thinking-label">Analysing decision record…</span>
            </div>
          </div>
        )}
      </div>

      {/* ── error ── */}
      {error && (
        <div className="qa-error" role="alert">
          ⚠️ {error}
        </div>
      )}

      {/* ── suggested questions ── */}
      {!hasStarted && (
        <div className="qa-suggestions">
          {suggestedQuestions.map((q) => (
            <button
              key={q}
              type="button"
              className="qa-suggestion-chip"
              onClick={() => handleSuggest(q)}
              disabled={sending}
            >
              {q}
            </button>
          ))}
        </div>
      )}

      {/* ── input form ── */}
      <form className="qa-form" onSubmit={handleSubmit}>
        <textarea
          ref={inputRef}
          className="qa-input"
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask about this decision… (e.g. 'Why was irrigation overridden?')"
          rows={2}
          disabled={sending}
          aria-label="Your question"
        />
        <button
          type="submit"
          className="qa-send-btn"
          disabled={sending || !input.trim()}
          aria-label="Send question"
          id="qa-send-btn"
        >
          {sending ? (
            <span className="spinner spinner--sm" />
          ) : (
            <>
              <span>Send</span>
              <span className="qa-send-hint">Ctrl ↵</span>
            </>
          )}
        </button>
      </form>
    </div>
  );
}
