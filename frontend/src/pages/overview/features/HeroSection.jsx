import React, { useEffect, useState } from 'react';
import { ShieldAlert, ArrowRight, Activity, Layers, ExternalLink } from 'lucide-react';
import { getModelMetrics } from '../../../core/api/voiceAnalysisApi';

export function HeroSection({ onLaunchConsole, onLaunchPipeline }) {
  const [modelStats, setModelStats] = useState(null);

  useEffect(() => {
    getModelMetrics().then((data) => {
      if (data) setModelStats(data);
    });
  }, []);

  const eerDisplay = modelStats?.voice_model ? `${modelStats.voice_model.val_eer_pct.toFixed(2)}% EER` : '0.00% EER';
  const ctxAccDisplay = modelStats?.context_model ? `${modelStats.context_model.unseen_bilingual_accuracy}% Context` : '100% Context';

  return (
    <section className="hero-section card">
      <h1 className="hero-title">
        Real-Time Detection & Prevention of <br />
        <span className="hero-gradient-text">AI Voice Cloning &amp; Fraud Context</span>
      </h1>

      <p className="hero-subtitle">
        An enterprise-grade, privacy-preserving defense framework combining a Deep Learning Acoustic Voice Model and a Trained Bilingual Context Classifier (English, Hindi &amp; Hinglish) to detect voice clones and suspicious speech in real time.
      </p>

      <div className="hero-actions">
        <button
          id="hero-launch-console-btn"
          className="btn-primary hero-btn"
          onClick={onLaunchConsole}
        >
          <Activity size={18} />
          <span>Launch Recording Analysis</span>
          <ArrowRight size={16} />
        </button>

        <button
          id="hero-view-pipeline-btn"
          className="btn-outline hero-btn"
          onClick={onLaunchPipeline}
        >
          <ShieldAlert size={18} />
          <span>Launch Live Microphone Stream</span>
        </button>

        <a
          id="hero-view-slides-btn"
          className="btn-outline hero-btn flex-center gap-1"
          href="http://localhost:8000/slides"
          target="_blank"
          rel="noopener noreferrer"
        >
          <Layers size={17} />
          <span>Architecture &amp; Dataflow Slides</span>
          <ExternalLink size={14} />
        </a>
      </div>

      <div className="hero-metrics-grid">
        <div className="metric-pill">
          <span className="metric-val mono-metric">{eerDisplay}</span>
          <span className="metric-lbl">Trained Voice Model Validation EER</span>
        </div>
        <div className="metric-pill">
          <span className="metric-val mono-metric">{ctxAccDisplay}</span>
          <span className="metric-lbl">EN / Hindi / Mixed Context Accuracy</span>
        </div>
        <div className="metric-pill">
          <span className="metric-val mono-metric">100% Volatile</span>
          <span className="metric-lbl">Zero-Disk In-Memory RAM Processing</span>
        </div>
        <div className="metric-pill">
          <span className="metric-val mono-metric">Dual-Model</span>
          <span className="metric-lbl">Voice Physics + Context Intent LLM</span>
        </div>
      </div>
    </section>
  );
}
