import React from 'react';
import { MessageSquare, AlertOctagon, UserCheck, UserX, ShieldAlert, Sparkles } from 'lucide-react';
import './SpeechTranscriptPanel.css';

export function SpeechTranscriptPanel({ speechAnalysis, modelMode = 'acoustic_only', isStreaming }) {
  const isContextEnabled = modelMode !== 'acoustic_only' || speechAnalysis?.enabled;
  if (!isContextEnabled && !speechAnalysis) return null;

  const analysis = speechAnalysis || {};
  if (analysis.enabled === false && modelMode === 'acoustic_only') {
    return (
      <div className="speech-transcript-card card clay-card animate-fade-in" id="speech-intent-panel">
        <div className="panel-header-row">
          <div className="panel-title-group">
            <MessageSquare size={18} className="text-dim" />
            <h3 className="panel-heading">Context & Spoken Words Scanner (Standby)</h3>
          </div>
          <span className="badge badge-neutral text-xs">Voice Analysis (Default Active)</span>
        </div>
        <p className="text-xs text-dim" style={{ margin: 0 }}>
          {analysis.llm_reasoning || 'Voice Analysis mode is active by default. Select "Voice + Context Analysis" above to transcribe spoken words and detect suspicious phrases.'}
        </p>
      </div>
    );
  }

  const transcript = analysis.transcript || '';
  const phrases = analysis.detected_phrases || [];
  const attribution = analysis.speaker_attribution || {};
  const reasoning = analysis.llm_reasoning || '';
  const semanticScore = analysis.semantic_threat_score ?? 0;
  const isCritThreat = semanticScore >= 70 || attribution.impersonation_mismatch;

  return (
    <div className="speech-transcript-card card clay-card animate-fade-in" id="speech-intent-panel">
      <div className="panel-header-row">
        <div className="panel-title-group">
          <MessageSquare size={18} className="text-accent" />
          <h3 className="panel-heading">Context Analysis: Spoken Words & Suspicious Phrase Scanner</h3>
        </div>
        <div className="flex-center gap-2">
          <span className="badge badge-accent flex-center gap-1">
            <Sparkles size={11} />
            <span>Trained Context ML + LLM</span>
          </span>
          <span className={`badge ${isCritThreat ? 'badge-danger' : semanticScore >= 40 || phrases.length > 0 ? 'badge-warning' : 'badge-safe'}`}>
            Context Risk: {semanticScore}%
          </span>
        </div>
      </div>

      <div className="transcript-main-grid">
        <div className="transcript-box-col clay-inset">
          <div className="transcript-box-header">
            <span className="transcript-label">Recognized Spoken Text</span>
            <span className="text-xs text-dim">In-Memory Speech-to-Text</span>
          </div>
          <p className="transcript-text">
            {transcript || (
              <span className="text-dim italic">
                {isStreaming
                  ? 'Listening live... Speak clearly to scan your words for suspicious intent.'
                  : 'Waiting for audio speech.'}
              </span>
            )}
          </p>
        </div>

        <div className="attribution-box-col clay-inset">
          <div className="attribution-header">
            <span className="attribution-label">Speaker & Context Verdict</span>
            {attribution.impersonation_mismatch ? <UserX size={16} className="text-danger" /> : <UserCheck size={16} className="text-safe" />}
          </div>
          <div className="attribution-details">
            <div className="attr-row">
              <span className="attr-title">Speaker Identity:</span>
              <span className="font-bold text-xs">{attribution.claimed_identity || 'Live Speaker'}</span>
            </div>
            <div className="attr-row">
              <span className="attr-title">Trained Classifier Score:</span>
              <span className="mono-metric font-bold text-xs">{analysis.ml_context_score ?? semanticScore}%</span>
            </div>
            <div className="attr-row">
              <span className="attr-title">Verdict:</span>
              <span className={`badge ${isCritThreat ? 'badge-danger' : semanticScore >= 40 ? 'badge-warning' : 'badge-safe'} text-xs`}>
                {analysis.context_verdict || (isCritThreat ? 'CRITICAL' : 'SAFE')}
              </span>
            </div>
          </div>
        </div>
      </div>

      {phrases.length > 0 && (
        <div className="flagged-phrases-container">
          <div className="phrases-header-row">
            <span className="phrases-heading flex-center gap-1">
              <AlertOctagon size={14} className="text-danger" />
              <span>Suspicious Words / Phrases Detected ({phrases.length})</span>
            </span>
          </div>
          <div className="phrases-chips-grid">
            {phrases.map((item, idx) => (
              <div key={idx} className="phrase-chip-card clay-inset">
                <div className="phrase-chip-top">
                  <span className="phrase-quote font-bold text-danger">&ldquo;{item.phrase}&rdquo;</span>
                  <span className={`badge ${item.severity === 'CRITICAL' ? 'badge-danger' : 'badge-warning'} text-xs`}>
                    {item.category}
                  </span>
                </div>
                <p className="phrase-desc text-dim text-xs">{item.description}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {reasoning && (
        <div className="cross-modal-reasoning-box clay-inset">
          <div className="reasoning-header">
            <ShieldAlert size={14} className="text-accent" />
            <span className="font-semibold text-xs text-accent">Simple Context Evaluation</span>
          </div>
          <p className="reasoning-body text-xs text-dim">{reasoning}</p>
        </div>
      )}
    </div>
  );
}

export default SpeechTranscriptPanel;
