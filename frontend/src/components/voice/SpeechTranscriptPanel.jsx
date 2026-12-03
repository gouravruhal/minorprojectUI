import React from 'react';
import { MessageSquare, AlertOctagon, Clock, ShieldAlert, Sparkles } from 'lucide-react';
import './SpeechTranscriptPanel.css';

export function SpeechTranscriptPanel({ speechAnalysis, modelMode = 'acoustic_only', isStreaming }) {
  if (modelMode === 'acoustic_only' && !speechAnalysis?.enabled) return null;

  const analysis = speechAnalysis || {};
  const transcript = analysis.transcript || '';
  const phrases = analysis.detected_phrases || [];
  const segments = analysis.utterance_segments || [];
  const reasoning = analysis.llm_reasoning || '';
  const semanticScore = analysis.semantic_threat_score ?? 0;
  const verdict = analysis.context_verdict || (semanticScore >= 70 ? 'ALERT' : semanticScore >= 40 ? 'SUSPICIOUS' : 'SAFE');
  const isAlert = verdict === 'ALERT';
  const isSuspicious = verdict === 'SUSPICIOUS';

  return (
    <div className="speech-transcript-card card clay-card animate-fade-in" id="speech-intent-panel">
      <div className="panel-header-row">
        <div className="panel-title-group">
          <MessageSquare size={18} className="text-accent" />
          <h3 className="panel-heading">Context Analysis: Full Speech Transcript &amp; Phrase Detection</h3>
        </div>
        <div className="flex-center gap-2">
          <span className="badge badge-accent flex-center gap-1">
            <Sparkles size={11} />
            <span>{analysis.model_used || 'Multi-Model + HF LLM'}</span>
          </span>
          <span className={`badge ${isAlert ? 'badge-danger' : isSuspicious ? 'badge-warning' : 'badge-safe'}`}>
            {verdict} ({semanticScore}%)
          </span>
        </div>
      </div>

      <div className="transcript-main-grid">
        <div className="transcript-box-col clay-inset">
          <div className="transcript-box-header">
            <span className="transcript-label">Complete Recognized Spoken Words</span>
            <span className="text-xs text-dim">{analysis.detected_language || 'EN / Hindi / Hinglish'}</span>
          </div>
          <p className="transcript-text">
            {transcript || (
              <span className="text-dim italic">
                {isStreaming ? 'Listening live... Speak clearly to transcribe and inspect your words.' : 'No spoken words recognized yet.'}
              </span>
            )}
          </p>
        </div>

        <div className="attribution-box-col clay-inset">
          <div className="attribution-header">
            <span className="attribution-label">Context Threat Tier Rules</span>
          </div>
          <div className="attribution-details text-xs">
            <div className="attr-row"><span className="attr-title">Verdict Tier:</span><span className={`badge ${isAlert ? 'badge-danger' : isSuspicious ? 'badge-warning' : 'badge-safe'} text-xs`}>{verdict}</span></div>
            <div className="attr-row"><span className="attr-title">Money / Manipulation:</span><span className="text-warning font-bold">SUSPICIOUS (40–69%)</span></div>
            <div className="attr-row"><span className="attr-title">Criminal / Threat / OTP:</span><span className="text-danger font-bold">ALERT (70–100%)</span></div>
          </div>
        </div>
      </div>

      {segments.length > 0 && (
        <div className="flagged-phrases-container">
          <div className="phrases-header-row">
            <span className="phrases-heading flex-center gap-1 text-accent" style={{ color: 'var(--accent-blue)' }}>
              <Clock size={14} /><span>Timestamped Dialogue Segments ({segments.length})</span>
            </span>
          </div>
          <div className="phrases-chips-grid">
            {segments.map((seg, idx) => (
              <div key={idx} className="phrase-chip-card clay-inset" style={{ borderLeftColor: seg.verdict === 'ALERT' ? '#ef4444' : seg.verdict === 'SUSPICIOUS' ? '#f59e0b' : '#22c55e' }}>
                <div className="phrase-chip-top">
                  <span className="mono-metric font-bold text-xs">[{seg.time_range}]</span>
                  <span className={`badge ${seg.verdict === 'ALERT' ? 'badge-danger' : seg.verdict === 'SUSPICIOUS' ? 'badge-warning' : 'badge-safe'} text-xs`}>
                    {seg.verdict} ({seg.risk_score}%)
                  </span>
                </div>
                <p className="phrase-desc text-xs">{seg.text}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {phrases.length > 0 && (
        <div className="flagged-phrases-container">
          <div className="phrases-header-row">
            <span className="phrases-heading flex-center gap-1">
              <AlertOctagon size={14} className="text-danger" />
              <span>Flagged Phrases ({phrases.length})</span>
            </span>
          </div>
          <div className="phrases-chips-grid">
            {phrases.map((item, idx) => (
              <div key={idx} className="phrase-chip-card clay-inset" style={{ borderLeftColor: item.severity === 'ALERT' ? '#ef4444' : '#f59e0b' }}>
                <div className="phrase-chip-top">
                  <span className={`phrase-quote font-bold ${item.severity === 'ALERT' ? 'text-danger' : 'text-warning'}`}>&ldquo;{item.phrase}&rdquo;</span>
                  <span className={`badge ${item.severity === 'ALERT' ? 'badge-danger' : 'badge-warning'} text-xs`}>{item.severity}: {item.category}</span>
                </div>
                <p className="phrase-desc text-dim text-xs">{item.description}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {reasoning && (
        <div className="cross-modal-reasoning-box clay-inset">
          <div className="reasoning-header"><ShieldAlert size={14} className="text-accent" /><span className="font-semibold text-xs text-accent">LLM Context Evaluation</span></div>
          <p className="reasoning-body text-xs text-dim">{reasoning}</p>
        </div>
      )}
    </div>
  );
}

export default SpeechTranscriptPanel;
