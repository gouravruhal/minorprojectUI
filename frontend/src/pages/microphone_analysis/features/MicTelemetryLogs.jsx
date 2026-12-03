import React from 'react';
import { Terminal } from 'lucide-react';

function formatForensicDiagnosis(log, isCrit, isElev) {
  const speech = log.speechTextAnalysis || log.speech_text_analysis;
  const ctxRisk = Number(log.contextDetectionRisk ?? log.context_detection_risk ?? 0);
  if (speech?.enabled && speech?.has_speech && ctxRisk >= 40) {
    const phrases = (speech.detected_phrases || []).map((p) => `"${p.phrase}"`).slice(0, 2).join(', ');
    return `Spoken Context Alert (${ctxRisk}%): ${phrases || speech.transcript?.slice(0, 48)}`;
  }

  const dsp = log.dspFeatures;
  const isSwap = log.voiceSwap ||
    log.speakerVerification?.voice_swap_detected ||
    log.speakerVerification?.vip_verification?.impersonation_detected;

  if (isSwap) {
    const matchPct = log.speakerVerification?.vip_verification?.voiceprint_match_pct ?? 0;
    return `Impersonation Mismatch: Voiceprint match ${Math.round(matchPct)}% (Threshold: 82%)`;
  }

  if (dsp) {
    const pitch = Math.round(dsp.f0_pitch_hz ?? dsp.f0_mean ?? 0);
    const jitter = Number(dsp.jitter_percent ?? (dsp.jitter_ppq ? dsp.jitter_ppq * 100 : 0)).toFixed(2);
    if (isCrit) {
      return `AI Voice Signature: Pitch ${pitch}Hz, Suppressed Jitter ${jitter}%`;
    }
    if (isElev) {
      return `Suspicious Prosody: Jitter ${jitter}%, Pitch ${pitch}Hz`;
    }
    return speech?.enabled && speech?.has_speech
      ? `Human Speech: "${speech.transcript.slice(0, 38)}"`
      : `Natural Human Voice: F0 ${pitch}Hz, Jitter ${jitter}%`;
  }

  return isCrit ? 'High-Risk Voice / Content Anomaly Detected' : isElev ? 'Caution: Elevated Risk Signal' : 'Normal Human Voice Pattern';
}

export function MicTelemetryLogs({ logs = [], modelMode = 'acoustic_only' }) {
  const showVoice = modelMode !== 'context_llm_only';
  const showContext = modelMode !== 'acoustic_only';

  return (
    <div className="mic-telemetry-logs-card card clay-card">
      <div className="panel-header-row">
        <div className="panel-title-group">
          <Terminal size={18} className="text-accent" />
          <h3 className="panel-heading">Live Evaluation Logs (Every 2s)</h3>
        </div>
        <span className="mono-metric text-dim text-xs">
          Total Cycles: {logs.length}
        </span>
      </div>

      <div className="telemetry-table-container clay-inset">
        {logs.length === 0 ? (
          <div className="empty-logs-placeholder text-dim text-xs">
            Awaiting live audio. Click &quot;Start Mic Stream&quot; above to begin real-time analysis.
          </div>
        ) : (
          <table className="telemetry-table">
            <thead>
              <tr>
                <th>Time</th>
                <th>Interval</th>
                <th>Overall</th>
                {showVoice && <th>Voice</th>}
                {showContext && <th>Context</th>}
                <th>Status</th>
                <th>Diagnosis / Words</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {logs.slice(0, 50).map((log, idx) => {
                const isCrit = log.threatTier === 'CRITICAL' || log.riskScore >= 70;
                const isElev = log.threatTier === 'WARN' || log.threatTier === 'ELEVATED' || (log.riskScore >= 40 && !isCrit);
                const vRisk = log.voiceDetectionRisk ?? log.voice_detection_risk ?? log.riskScore;
                const cRisk = log.contextDetectionRisk ?? log.context_detection_risk ?? 0;

                return (
                  <tr key={idx} className={isCrit ? 'row-alert' : ''}>
                    <td className="mono-metric text-xs">{log.timeLabel}</td>
                    <td className="mono-metric text-xs">#{log.chunkId} ({log.timestampSec}s)</td>
                    <td className="mono-metric text-xs font-bold">
                      <span className={isCrit ? 'text-danger' : isElev ? 'text-warning' : 'text-safe'}>
                        {log.riskScore}%
                      </span>
                    </td>
                    {showVoice && <td className="mono-metric text-xs">{vRisk !== null ? `${Number(vRisk).toFixed(0)}%` : '--'}</td>}
                    {showContext && <td className="mono-metric text-xs">{cRisk !== null ? `${Number(cRisk).toFixed(0)}%` : '--'}</td>}
                    <td>
                      <span className={`badge ${isCrit ? 'badge-danger' : isElev ? 'badge-warning' : 'badge-safe'}`}>
                        {log.threatTier}
                      </span>
                    </td>
                    <td className="text-xs text-dim">{formatForensicDiagnosis(log, isCrit, isElev)}</td>
                    <td><span className="mono-metric text-xs text-accent">{log.action}</span></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

export default MicTelemetryLogs;
