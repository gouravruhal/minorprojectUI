import React from 'react';
import { Layers, Cpu, MessageSquareQuote, Check } from 'lucide-react';

export const MODEL_MODES = [
  {
    id: 'acoustic_only',
    title: 'Voice Analysis (Default)',
    shortLabel: 'Voice Analysis (Default)',
    badge: 'Default',
    icon: Cpu,
    desc: 'Uses the Deep Learning Voice Model to detect AI clones, synthetic vocoders, and vocal physics using audio only.'
  },
  {
    id: 'both',
    title: 'Voice + Context Analysis',
    shortLabel: 'Voice + Context Analysis',
    badge: 'Deep Model + Context LLM',
    icon: Layers,
    desc: 'Runs BOTH the Deep Learning Voice Model AND the trained Context Analysis LLM to scan spoken words for fraud phrases and trigger risk alerts.'
  },
  {
    id: 'context_llm_only',
    title: 'Context Analysis Only',
    shortLabel: 'Context Analysis Only',
    badge: 'Words & Intent LLM',
    icon: MessageSquareQuote,
    desc: 'Transcribes speech from your recording or microphone and uses the trained Context Classifier LLM to detect suspicious phrases.'
  }
];

export function ModelAnalysisSelector({ selectedMode = 'acoustic_only', onSelectMode, disabled = false }) {
  return (
    <div className="model-selector-card card clay-card animate-fade-in" id="model-analysis-selector">
      <div className="panel-header-row">
        <div className="panel-title-group">
          <Layers size={18} className="text-accent" />
          <h3 className="panel-heading">Select AI Detection Mode</h3>
        </div>
        <span className="badge badge-accent text-xs">
          Active: {MODEL_MODES.find((m) => m.id === selectedMode)?.shortLabel || 'Voice Analysis (Default)'}
        </span>
      </div>

      <div className="model-modes-grid">
        {MODEL_MODES.map((mode) => {
          const Icon = mode.icon;
          const isSelected = selectedMode === mode.id;

          return (
            <button
              key={mode.id}
              type="button"
              disabled={disabled}
              className={`model-mode-btn clay-inset ${isSelected ? 'active-mode' : ''}`}
              onClick={() => onSelectMode?.(mode.id)}
            >
              <div className="mode-btn-header">
                <div className="flex-center gap-2">
                  <div className={`mode-icon-box ${isSelected ? 'icon-active' : ''}`}>
                    <Icon size={16} />
                  </div>
                  <span className="mode-btn-title font-bold text-xs">{mode.shortLabel}</span>
                </div>
                {isSelected ? (
                  <span className="badge badge-safe text-xs flex-center gap-1">
                    <Check size={10} />
                    <span>Selected</span>
                  </span>
                ) : (
                  <span className="badge badge-neutral text-xs">{mode.badge}</span>
                )}
              </div>
              <p className="mode-btn-desc text-dim text-xs">{mode.desc}</p>
            </button>
          );
        })}
      </div>
    </div>
  );
}

export default ModelAnalysisSelector;
