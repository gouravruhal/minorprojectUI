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
  const hasData = voiceRisk !== null || compositeRisk !== null;
  const vRisk = hasData ? Number(voiceRisk ?? 0) : 0;
  const cRisk = hasData ? Number(contextRisk ?? 0) : 0;
  const fRisk = hasData ? Number(compositeRisk ?? 0) : 0;
  const isContextActive = analysisMode !== 'acoustic_only';

  const getTierClass = (score) => (score >= 70 ? 'tier-critical' : score >= 40 ? 'tier-warn' : 'tier-safe');
  const modeLabel = analysisMode === 'acoustic_only'
    ? 'Voice Analysis (Default)'
    : analysisMode === 'context_llm_only'
    ? 'Context Analysis Only'
    : 'Voice + Context Analysis';

  const simpleCalculationNote = !hasData
    ? (isStreaming ? 'Listening to audio and running real-time analysis...' : 'Start microphone or upload audio to view risk results.')
    : !isContextActive
    ? `Voice Risk: ${vRisk.toFixed(1)}% -> Overall Risk: ${fRisk.toFixed(1)}% (${threatTier}). Switch to "Voice + Context Analysis" to also scan spoken words.`
    : analysisMode === 'context_llm_only'
    ? `Context Words Risk: ${cRisk.toFixed(1)}% -> Overall Risk: ${fRisk.toFixed(1)}% (${threatTier}).`
    : `Voice Risk (${vRisk.toFixed(1)}%) + Context Words Risk (${cRisk.toFixed(1)}%) -> Overall Risk: ${fRisk.toFixed(1)}% (${threatTier}).`;

  return (
    <div className="dual-risk-panel card clay-card animate-fade-in" id="dual-risk-meter-section">
      <div className="panel-header-row">
        <div className="panel-title-group">
          <Activity size={18} className="text-accent" />
          <h3 className="panel-heading">Risk Calculation & Simple Results</h3>
        </div>
        <span className="badge badge-accent text-xs">Mode: {modeLabel}</span>
      </div>

      <div className="dual-meters-grid">
        <div className={`risk-subcard clay-inset ${hasData ? getTierClass(vRisk) : ''}`}>
          <div className="meter-card-header">
            <div className="flex-center gap-1">
              <Cpu size={15} className="text-accent" />
              <span className="meter-title font-bold text-xs">Voice Deepfake Risk</span>
            </div>
            <span className={`badge ${!hasData ? 'badge-neutral' : vRisk >= 70 ? 'badge-danger' : vRisk >= 40 ? 'badge-warning' : 'badge-safe'} text-xs`}>
              {!hasData ? 'READY' : vRisk >= 70 ? 'AI CLONE' : vRisk >= 40 ? 'SUSPECT' : 'HUMAN'}
            </span>
          </div>
          <div className="meter-score-row">
            <span className="big-meter-val mono-metric">{hasData ? `${vRisk.toFixed(1)}%` : '--'}</span>
            <div className="meter-track-bg">
              <div className="meter-fill-bar" style={{ width: hasData ? `${Math.min(100, Math.max(0, vRisk))}%` : '0%' }} />
            </div>
          </div>
          <div className="meter-breakdown-list text-xs text-dim">
            <div className="breakdown-item">
              <span>Voice Physics:</span>
              <span className="font-bold">{!hasData ? '--' : vRisk >= 50 ? 'Synthetic / AI Signature' : 'Natural Human Voice'}</span>
            </div>
          </div>
        </div>

        <div className={`risk-subcard clay-inset ${hasData && isContextActive ? getTierClass(cRisk) : ''}`}>
          <div className="meter-card-header">
            <div className="flex-center gap-1">
              <MessageSquareQuote size={15} className="text-warning" />
              <span className="meter-title font-bold text-xs">Context & Spoken Words Risk</span>
            </div>
            <span className={`badge ${!isContextActive ? 'badge-neutral' : !hasData ? 'badge-neutral' : cRisk >= 70 ? 'badge-danger' : cRisk >= 40 ? 'badge-warning' : 'badge-safe'} text-xs`}>
              {!isContextActive ? 'OFF' : !hasData ? 'READY' : cRisk >= 70 ? 'HIGH THREAT' : cRisk >= 40 ? 'SUSPICIOUS' : 'SAFE TEXT'}
            </span>
          </div>
          <div className="meter-score-row">
            <span className="big-meter-val mono-metric">{!isContextActive ? 'OFF' : hasData ? `${cRisk.toFixed(1)}%` : '--'}</span>
            <div className="meter-track-bg">
              <div className="meter-fill-bar" style={{ width: hasData && isContextActive ? `${Math.min(100, Math.max(0, cRisk))}%` : '0%' }} />
            </div>
          </div>
          <div className="meter-breakdown-list text-xs text-dim">
            <div className="breakdown-item">
              <span>Suspicious Phrases:</span>
              <span className="font-bold text-danger">
                {!isContextActive ? 'Enable Context Mode' : speechAnalysis?.detected_phrases?.length ? `${speechAnalysis.detected_phrases.length} flagged` : 'None detected'}
              </span>
            </div>
          </div>
        </div>

        <div className={`risk-subcard clay-inset verdict-subcard ${hasData ? getTierClass(fRisk) : ''}`}>
          <div className="meter-card-header">
            <div className="flex-center gap-1">
              <ShieldAlert size={15} className="text-safe" />
              <span className="meter-title font-bold text-xs">Final Risk & Alert Status</span>
            </div>
            <span className={`badge ${!hasData ? 'badge-neutral' : threatTier === 'CRITICAL' ? 'badge-danger' : threatTier === 'WARN' ? 'badge-warning' : 'badge-safe'} text-xs`}>
              {hasData ? threatTier : 'STANDBY'}
            </span>
          </div>
          <div className="meter-score-row">
            <span className="big-meter-val mono-metric">{hasData ? `${fRisk.toFixed(1)}%` : '--'}</span>
            <div className="meter-track-bg">
              <div className="meter-fill-bar active-verdict-fill" style={{ width: hasData ? `${Math.min(100, Math.max(0, fRisk))}%` : '0%' }} />
            </div>
          </div>
          <div className="meter-breakdown-list text-xs text-dim">
            <div className="breakdown-item">
              <span>System Action:</span>
              <span className="font-bold text-accent">{hasData ? action : 'Awaiting Audio'}</span>
            </div>
          </div>
        </div>
      </div>

      <div className="clay-inset text-xs text-main" style={{ padding: '0.75rem 1rem', borderRadius: '10px' }}>
        <strong>Simple Summary: </strong>{simpleCalculationNote}
      </div>
    </div>
  );
}

export default DualRiskMeterPanel;
