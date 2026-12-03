import React from 'react';
import { Cpu, MessageSquareQuote, ShieldAlert, Activity } from 'lucide-react';
import './DualRiskMeterPanel.css';

export function DualRiskMeterPanel({
  voiceRisk = null,
  contextRisk = null,
  compositeRisk = null,
  threatTier = 'STANDBY',
  action = 'CONTINUE_MONITORING',
  analysisMode = 'acoustic_only',
  speechAnalysis = null,
  isStreaming = false
}) {
  const isVoiceOnly = analysisMode === 'acoustic_only';
  const isContextOnly = analysisMode === 'context_llm_only' || analysisMode === 'context';
  const isBoth = !isVoiceOnly && !isContextOnly;

  const hasData = compositeRisk !== null || (isVoiceOnly ? voiceRisk !== null : contextRisk !== null);
  const vRisk = voiceRisk !== null ? Number(voiceRisk) : 0;
  const cRisk = contextRisk !== null ? Number(contextRisk) : 0;
  const fRisk = compositeRisk !== null ? Number(compositeRisk) : (isContextOnly ? cRisk : vRisk);

  const cVerdict = speechAnalysis?.context_verdict || (cRisk >= 70 ? 'ALERT' : cRisk >= 40 ? 'SUSPICIOUS' : 'SAFE');
  const getTierClass = (score) => (score >= 70 ? 'tier-critical' : score >= 40 ? 'tier-warn' : 'tier-safe');
  const modeLabel = isVoiceOnly ? 'Voice Analysis (Default)' : isContextOnly ? 'Context Analysis Only' : 'Voice + Context (Both)';
  const classProbs = speechAnalysis?.class_probabilities;

  const summaryNote = !hasData
    ? (isStreaming ? 'Listening to live stream and processing...' : 'Upload an audio/video file or start your microphone to run analysis.')
    : isVoiceOnly
    ? `Voice Analysis Only -> Voice Deepfake Risk: ${vRisk.toFixed(1)}% (${threatTier}). Switch to Context or Both mode to scan spoken words.`
    : isContextOnly
    ? `Context Analysis Only -> Spoken Context Verdict: ${cVerdict} (${cRisk.toFixed(1)}% Threat Risk).`
    : `Both Models -> Voice Risk (${vRisk.toFixed(1)}%) + Context Words Risk (${cRisk.toFixed(1)}%) -> Verdict: ${threatTier} (${fRisk.toFixed(1)}%).`;

  return (
    <div className="dual-risk-panel card clay-card animate-fade-in" id="dual-risk-meter-section">
      <div className="panel-header-row">
        <div className="panel-title-group">
          <Activity size={18} className="text-accent" />
          <h3 className="panel-heading">Active Model Output &amp; Risk Summary</h3>
        </div>
        <span className="badge badge-accent text-xs">Active: {modeLabel}</span>
      </div>

      <div className="dual-meters-grid">
        {!isContextOnly && (
          <div className={`risk-subcard clay-inset ${hasData ? getTierClass(vRisk) : ''}`}>
            <div className="meter-card-header">
              <div className="flex-center gap-1"><Cpu size={15} className="text-accent" /><span className="meter-title font-bold text-xs">Voice Deepfake Risk</span></div>
              <span className={`badge ${!hasData ? 'badge-neutral' : vRisk >= 70 ? 'badge-danger' : vRisk >= 40 ? 'badge-warning' : 'badge-safe'} text-xs`}>
                {!hasData ? 'READY' : vRisk >= 70 ? 'AI CLONE' : vRisk >= 40 ? 'SUSPECT' : 'HUMAN VOICE'}
              </span>
            </div>
            <div className="meter-score-row">
              <span className="big-meter-val mono-metric">{hasData ? `${vRisk.toFixed(1)}%` : '--'}</span>
              <div className="meter-track-bg"><div className="meter-fill-bar" style={{ width: hasData ? `${Math.min(100, Math.max(0, vRisk))}%` : '0%' }} /></div>
            </div>
            <div className="meter-breakdown-list text-xs text-dim">
              <div className="breakdown-item"><span>Vocal Physics:</span><span className="font-bold">{!hasData ? '--' : vRisk >= 50 ? 'Neural Vocoder Signature' : 'Natural Human Phonation'}</span></div>
            </div>
          </div>
        )}

        {!isVoiceOnly && (
          <div className={`risk-subcard clay-inset ${hasData ? getTierClass(cRisk) : ''}`}>
            <div className="meter-card-header">
              <div className="flex-center gap-1"><MessageSquareQuote size={15} className="text-warning" /><span className="meter-title font-bold text-xs">Context &amp; Words Threat</span></div>
              <span className={`badge ${!hasData ? 'badge-neutral' : cVerdict === 'ALERT' ? 'badge-danger' : cVerdict === 'SUSPICIOUS' ? 'badge-warning' : 'badge-safe'} text-xs`}>
                {!hasData ? 'READY' : cVerdict}
              </span>
            </div>
            <div className="meter-score-row">
              <span className="big-meter-val mono-metric">{hasData ? `${cRisk.toFixed(1)}%` : '--'}</span>
              <div className="meter-track-bg"><div className="meter-fill-bar" style={{ width: hasData ? `${Math.min(100, Math.max(0, cRisk))}%` : '0%' }} /></div>
            </div>
            <div className="meter-breakdown-list text-xs text-dim">
              {classProbs ? (
                <div className="breakdown-item">
                  <span>3-Class Scores:</span>
                  <span className="font-bold">Safe {classProbs.safe_pct}% | Susp {classProbs.suspicious_pct}% | Alert {classProbs.alert_pct}%</span>
                </div>
              ) : (
                <div className="breakdown-item"><span>Rule:</span><span className="font-bold">Money/Manip → Suspicious | Crime → Alert</span></div>
              )}
            </div>
          </div>
        )}

        <div className={`risk-subcard clay-inset verdict-subcard ${hasData ? getTierClass(fRisk) : ''}`}>
          <div className="meter-card-header">
            <div className="flex-center gap-1"><ShieldAlert size={15} className="text-safe" /><span className="meter-title font-bold text-xs">Final Verdict &amp; Action</span></div>
            <span className={`badge ${!hasData ? 'badge-neutral' : threatTier === 'CRITICAL' || cVerdict === 'ALERT' ? 'badge-danger' : threatTier === 'WARN' || cVerdict === 'SUSPICIOUS' ? 'badge-warning' : 'badge-safe'} text-xs`}>
              {!hasData ? 'STANDBY' : isContextOnly ? cVerdict : threatTier}
            </span>
          </div>
          <div className="meter-score-row">
            <span className="big-meter-val mono-metric">{hasData ? `${fRisk.toFixed(1)}%` : '--'}</span>
            <div className="meter-track-bg"><div className="meter-fill-bar active-verdict-fill" style={{ width: hasData ? `${Math.min(100, Math.max(0, fRisk))}%` : '0%' }} /></div>
          </div>
          <div className="meter-breakdown-list text-xs text-dim">
            <div className="breakdown-item"><span>Recommended Action:</span><span className="font-bold text-accent">{hasData ? action : 'Awaiting Media'}</span></div>
          </div>
        </div>
      </div>

      <div className="clay-inset text-xs text-main" style={{ padding: '0.75rem 1rem', borderRadius: '10px' }}>
        <strong>Simple Summary: </strong>{summaryNote}
      </div>
    </div>
  );
}

export default DualRiskMeterPanel;
