/**
 * src/components/common/VoiceSpeaker.tsx
 *
 * Professional Browser-Native Speech Synthesis (TTS) Reader for Agricultural Advisories.
 * Supports multilingual readout (Hindi, Telugu, Marathi, English) with voice selection,
 * play/pause/stop state management, and animated audio soundwave visualizer.
 */

import { useEffect, useRef, useState } from 'react';

interface VoiceSpeakerProps {
  text: string;
  lang?: 'en' | 'hi' | 'te' | 'mr';
  label?: string;
}

const LANG_BCP47_MAP: Record<string, string[]> = {
  hi: ['hi-IN', 'hi'],
  te: ['te-IN', 'te'],
  mr: ['mr-IN', 'mr'],
  en: ['en-IN', 'en-US', 'en-GB', 'en'],
};

const LANG_LABEL_MAP: Record<string, string> = {
  en: 'English',
  hi: 'हिन्दी (Hindi)',
  te: 'తెలుగు (Telugu)',
  mr: 'मराठी (Marathi)',
};

/** Clean markdown syntax for smooth natural speech */
function sanitizeForSpeech(raw: string): string {
  return raw
    .replace(/\*\*(.*?)\*\*/g, '$1') // remove bold
    .replace(/\*(.*?)\*/g, '$1')     // remove italics
    .replace(/#+\s*/g, '')          // remove headings
    .replace(/^-\s*/gm, '')          // remove dashes/bullets
    .replace(/^\d+\.\s*/gm, '')      // remove numbering prefixes
    .replace(/[`_~>]/g, '')          // remove markdown formatting
    .replace(/\s+/g, ' ')            // normalize whitespace
    .trim();
}

export default function VoiceSpeaker({ text, lang = 'en', label }: VoiceSpeakerProps) {
  const [supported] = useState(
    () => typeof window !== 'undefined' && 'speechSynthesis' in window,
  );
  const [isPlaying, setIsPlaying] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const utteranceRef = useRef<SpeechSynthesisUtterance | null>(null);

  useEffect(() => {
    if (!supported) return;

    const updateVoices = () => {
      const available = window.speechSynthesis.getVoices();
      setVoices(available);
    };

    updateVoices();
    window.speechSynthesis.onvoiceschanged = updateVoices;

    return () => {
      window.speechSynthesis.cancel();
    };
  }, [supported]);

  // Stop any active speech if text or language changes
  useEffect(() => {
    if (!supported) return;
    window.speechSynthesis.cancel();
    return () => {
      window.speechSynthesis.cancel();
    };
  }, [text, lang, supported]);

  if (!supported || !text.trim()) {
    return null;
  }

  const handlePlay = () => {
    window.speechSynthesis.cancel();

    const cleanText = sanitizeForSpeech(text);
    if (!cleanText) return;

    const utterance = new SpeechSynthesisUtterance(cleanText);
    utteranceRef.current = utterance;

    // Determine target BCP-47 codes
    const candidateCodes = LANG_BCP47_MAP[lang] || ['en-US'];

    // Attempt to match system voice
    let matchedVoice = voices.find(v => candidateCodes.some(c => v.lang.toLowerCase().startsWith(c.toLowerCase())));
    if (!matchedVoice && lang !== 'en') {
      // Fallback: check if voice name includes language name
      matchedVoice = voices.find(v => v.name.toLowerCase().includes(lang === 'hi' ? 'hindi' : lang === 'te' ? 'telugu' : 'marathi'));
    }

    if (matchedVoice) {
      utterance.voice = matchedVoice;
      utterance.lang = matchedVoice.lang;
    } else {
      utterance.lang = candidateCodes[0];
    }

    utterance.rate = 0.95; // Slightly slower for clear agronomic instructions
    utterance.pitch = 1.0;

    setIsPlaying(true);
    setIsPaused(false);

    utterance.onstart = () => {
      setIsPlaying(true);
      setIsPaused(false);
    };

    utterance.onend = () => {
      setIsPlaying(false);
      setIsPaused(false);
    };

    utterance.onerror = (e) => {
      console.warn('SpeechSynthesis error:', e);
      setIsPlaying(false);
      setIsPaused(false);
    };

    window.speechSynthesis.speak(utterance);
  };

  const handlePause = () => {
    if (window.speechSynthesis.speaking && !window.speechSynthesis.paused) {
      window.speechSynthesis.pause();
      setIsPaused(true);
    }
  };

  const handleResume = () => {
    if (window.speechSynthesis.paused) {
      window.speechSynthesis.resume();
      setIsPaused(false);
    }
  };

  const handleStop = () => {
    window.speechSynthesis.cancel();
    setIsPlaying(false);
    setIsPaused(false);
  };

  return (
    <div className="voice-speaker-container">
      {!isPlaying && !isPaused ? (
        <button
          type="button"
          onClick={handlePlay}
          className="btn-voice-play"
          title={`Read aloud in ${LANG_LABEL_MAP[lang] || lang}`}
          id="listen-advisory-btn"
        >
          <span className="btn-voice-play__icon">🔊</span>
          <span>{label || `Listen to Advisory (${LANG_LABEL_MAP[lang] || lang})`}</span>
        </button>
      ) : (
        <div className="voice-speaker-controls">
          <div className="voice-soundwave">
            <span className={`voice-bar ${!isPaused ? 'voice-bar--anim' : ''}`} />
            <span className={`voice-bar ${!isPaused ? 'voice-bar--anim delay-1' : ''}`} />
            <span className={`voice-bar ${!isPaused ? 'voice-bar--anim delay-2' : ''}`} />
            <span className={`voice-bar ${!isPaused ? 'voice-bar--anim delay-3' : ''}`} />
          </div>

          <span className="voice-playing-label">
            {isPaused ? 'Paused' : `Reading in ${LANG_LABEL_MAP[lang] || lang}…`}
          </span>

          {isPaused ? (
            <button
              type="button"
              onClick={handleResume}
              className="btn-voice-action"
              title="Resume Audio"
            >
              ▶ Resume
            </button>
          ) : (
            <button
              type="button"
              onClick={handlePause}
              className="btn-voice-action"
              title="Pause Audio"
            >
              ⏸ Pause
            </button>
          )}

          <button
            type="button"
            onClick={handleStop}
            className="btn-voice-action btn-voice-action--stop"
            title="Stop Audio"
          >
            ⏹ Stop
          </button>
        </div>
      )}
    </div>
  );
}
