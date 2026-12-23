import { useState, useEffect, useCallback } from 'react';
import { useSelector } from 'react-redux';
import { RefreshCw } from 'lucide-react';
import { fetchFeedback, fetchModels, retrainModels } from '../services/api';
import { selectIsViewer } from '../store/slices/authSlice';
import StatusBadge from '../components/ui/StatusBadge';
import EmptyState from '../components/ui/EmptyState';
import { useToast } from '../components/ui/ToastProvider';

const display = (value) => value === null || value === undefined || value === '' ? '—' : value;

const formatPercent = (value, digits = 1) => {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '—';
  return `${(value * 100).toFixed(digits)}%`;
};

export default function ModelHealth() {
  const isViewer = useSelector(selectIsViewer);
  const { showToast } = useToast();
  const [models, setModels] = useState([]);
  const [pipeline, setPipeline] = useState(null);
  const [feedback, setFeedback] = useState([]);
  const [loading, setLoading] = useState(true);
  const [retraining, setRetraining] = useState(false);
  const [error, setError] = useState(null);

  const loadAll = useCallback(async () => {
    try {
      const [modelRes, fbRes] = await Promise.all([fetchModels(), fetchFeedback()]);
      setModels(Array.isArray(modelRes?.models) ? modelRes.models : []);
      setPipeline(modelRes?.pipeline ?? null);
      setFeedback(Array.isArray(fbRes?.feedback) ? fbRes.feedback : []);
      setError(null);
    } catch {
      setError('Unable to load model health');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(loadAll, 0);
    return () => clearTimeout(timer);
  }, [loadAll]);

  const handleRetrain = async () => {
    setRetraining(true);
    try {
      const res = await retrainModels(true);
      if (res?.status === 'PROMOTED') {
        showToast(`Model v${res.version} fitted and promoted`, 'success');
      } else {
        showToast(res?.reason || `Retrain status: ${res?.status ?? 'UNKNOWN'}`, 'warning');
      }
      await loadAll();
    } catch {
      showToast('Model retrain failed', 'error');
    } finally {
      setRetraining(false);
    }
  };

  const kpis = [
    ['Model Status', pipeline?.model_fitted ? 'FITTED' : 'COLLECTING'],
    ['Version', pipeline?.model_version || '0.0.0'],
    ['Tracked Assets', pipeline?.tracked_assets ?? 0],
    ['Training Buffer', pipeline?.training_buffer_size ?? 0],
    ['Accepted / Rejected', `${pipeline?.accepted_observations ?? 0} / ${pipeline?.rejected_observations ?? 0}`],
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-heading)]">Model Health</h1>
          <p className="text-[11px] text-[var(--text-muted)] mt-0.5">Online IsolationForest pipeline, model versions, and analyst feedback journal</p>
        </div>
        {!isViewer && (
          <button
            type="button"
            onClick={handleRetrain}
            disabled={retraining}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded disabled:opacity-50"
            style={{ background: 'var(--accent)', color: '#fff' }}
          >
            <RefreshCw size={12} className={retraining ? 'animate-spin' : ''} />
            {retraining ? 'Retraining…' : 'Retrain Model'}
          </button>
        )}
      </div>

      {error && (
        <div className="rounded px-3 py-2 text-xs" style={{ background: 'rgba(239,68,68,0.08)', border: '1px solid rgba(239,68,68,0.2)', color: 'var(--color-threat)' }}>
          {error}
        </div>
      )}

      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {kpis.map(([label, val]) => (
          <div key={label} className="rounded px-3 py-2.5" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
            <div className="text-[10px] font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>{label}</div>
            <div className="text-sm font-semibold font-mono mt-1" style={{ color: 'var(--text-heading)' }}>{loading ? '—' : val}</div>
          </div>
        ))}
      </div>

      <div className="rounded overflow-hidden" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
        <div className="px-3 py-2" style={{ borderBottom: '1px solid var(--border-subtle)' }}>
          <span className="text-xs font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Registered Models</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead>
              <tr style={{ background: 'var(--bg-inset)', borderBottom: '1px solid var(--border-subtle)' }}>
                {['Model', 'Version', 'Status', 'Dataset', 'Accuracy', 'FP Rate'].map((h) => (
                  <th key={h} className="px-3 py-2 text-[10px] font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="text-xs">
              {loading && <tr><td className="px-3 py-6 text-center" style={{ color: 'var(--text-muted)' }} colSpan={6}>Loading...</td></tr>}
              {!loading && models.length === 0 && (
                <tr><td colSpan={6}><EmptyState title="No models registered yet" detail="Models register automatically once 50 trusted flows are collected or Retrain is run" /></td></tr>
              )}
              {models.map((model) => (
                <tr key={model.model_id ?? model.name} style={{ borderBottom: '1px solid var(--border-subtle)' }}>
                  <td className="px-3 py-2">
                    <div className="font-medium" style={{ color: 'var(--text-heading)' }}>{display(model.name)}</div>
                    <div className="text-[10px] font-mono" style={{ color: 'var(--text-muted)' }}>{display(model.model_id)}</div>
                  </td>
                  <td className="px-3 py-2 font-mono" style={{ color: 'var(--text-secondary)' }}>{model.version ? `v${model.version}` : '—'}</td>
                  <td className="px-3 py-2"><StatusBadge value={model.status} /></td>
                  <td className="px-3 py-2 font-mono" style={{ color: 'var(--text-secondary)' }}>{display(model.dataset_version)}</td>
                  <td className="px-3 py-2 font-mono" style={{ color: 'var(--status-healthy)' }}>{formatPercent(model.validation_metrics?.accuracy)}</td>
                  <td className="px-3 py-2 font-mono" style={{ color: 'var(--status-warning)' }}>{formatPercent(model.validation_metrics?.false_positive_rate, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="rounded overflow-hidden" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
        <div className="px-3 py-2 flex items-center justify-between" style={{ borderBottom: '1px solid var(--border-subtle)' }}>
          <span className="text-xs font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Analyst Feedback Journal</span>
          <span className="text-[11px] font-mono" style={{ color: 'var(--text-muted)' }}>{feedback.length} labels</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left font-mono text-xs">
            <thead>
              <tr style={{ background: 'var(--bg-inset)', borderBottom: '1px solid var(--border-subtle)' }}>
                {['ID', 'Event ID', 'Analyst', 'Label', 'Features', 'Reason'].map((h) => (
                  <th key={h} className="px-3 py-2 text-[10px] font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {feedback.length === 0 && (
                <tr><td colSpan={6}><EmptyState title="No feedback recorded" detail="Label alerts as True Positive, False Positive, or Benign in IDS Alerts" /></td></tr>
              )}
              {feedback.map((item) => (
                <tr key={item.feedback_id} style={{ borderBottom: '1px solid var(--border-subtle)' }}>
                  <td className="px-3 py-2" style={{ color: 'var(--color-primary)' }}>{item.feedback_id}</td>
                  <td className="px-3 py-2" style={{ color: 'var(--text-secondary)' }}>{item.event_id}</td>
                  <td className="px-3 py-2" style={{ color: 'var(--text-secondary)' }}>{item.analyst_id}</td>
                  <td className="px-3 py-2"><StatusBadge value={item.label} /></td>
                  <td className="px-3 py-2" style={{ color: item.feature_vector ? 'var(--color-success)' : 'var(--text-muted)' }}>
                    {item.feature_vector ? `${item.feature_vector.length}D` : '—'}
                  </td>
                  <td className="px-3 py-2 font-sans" style={{ color: 'var(--text-secondary)' }}>{display(item.reason)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
