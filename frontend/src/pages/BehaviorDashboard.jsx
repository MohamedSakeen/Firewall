import { useState, useEffect, useCallback } from 'react';
import { RefreshCw } from 'lucide-react';
import { fetchBaselines, fetchDrift, evaluateTrustGate, fetchOpsHealth } from '../services/api';
import { connectSocket } from '../services/socket';

const critStyle = (crit) => {
  switch (String(crit ?? '').toUpperCase()) {
    case 'CRITICAL': return { background: 'rgba(239,68,68,0.1)', color: '#f87171' };
    case 'HIGH': return { background: 'rgba(245,158,11,0.1)', color: '#fbbf24' };
    case 'MEDIUM': return { background: 'rgba(59,130,246,0.1)', color: '#60a5fa' };
    default: return { background: 'rgba(107,114,128,0.12)', color: 'var(--text-muted)' };
  }
};

const statusStyle = (status) => {
  const value = String(status ?? '').toUpperCase();
  if (value === 'HEALTHY' || value === 'STABLE_READY' || value === 'STABLE') return { background: 'rgba(34,197,94,0.1)', color: '#4ade80' };
  if (value === 'DEGRADED' || value === 'COLLECTING' || value === 'CANDIDATE_BASELINE') return { background: 'rgba(234,179,8,0.1)', color: '#facc15' };
  return { background: 'rgba(107,114,128,0.12)', color: 'var(--text-muted)' };
};

const display = (value) => value === null || value === undefined || value === '' ? '—' : value;

export default function BehaviorDashboard() {
  const [baselines, setBaselines] = useState([]);
  const [drifts, setDrifts] = useState([]);
  const [learningStatus, setLearningStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [trustGateSample, setTrustGateSample] = useState({
    anomaly_score: '',
    threat_score: '',
    behavior_stability: '0.9',
    is_quarantined: false,
    is_malicious: false,
  });
  const [trustGateResult, setTrustGateResult] = useState(null);

  const loadData = useCallback(async () => {
    try {
      const [baseRes, driftRes, healthRes] = await Promise.all([
        fetchBaselines(),
        fetchDrift(),
        fetchOpsHealth(),
      ]);
      setBaselines(Array.isArray(baseRes?.baselines) ? baseRes.baselines : []);
      setDrifts(Array.isArray(driftRes?.drift_events) ? driftRes.drift_events : []);
      setLearningStatus(healthRes?.subsystems?.['Learning Engine']?.status ?? healthRes?.overall_status ?? null);
      setError(null);
    } catch {
      setError('Unable to load baseline telemetry');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(loadData, 0);
    const socket = connectSocket();
    const onUpdate = () => { loadData(); };
    socket.on('baseline.updated', onUpdate);
    socket.on('drift.detected', onUpdate);
    return () => {
      clearTimeout(timer);
      socket.off('baseline.updated', onUpdate);
      socket.off('drift.detected', onUpdate);
    };
  }, [loadData]);

  const testTrustGate = async () => {
    if (trustGateSample.anomaly_score === '' || trustGateSample.threat_score === '' || trustGateSample.behavior_stability === '') return;
    try {
      const res = await evaluateTrustGate({
        anomaly_score: Number(trustGateSample.anomaly_score),
        threat_score: Number(trustGateSample.threat_score),
        behavior_stability: Number(trustGateSample.behavior_stability),
        is_quarantined: Boolean(trustGateSample.is_quarantined),
        is_malicious: Boolean(trustGateSample.is_malicious),
      });
      setTrustGateResult(res);
    } catch {
      setTrustGateResult(null);
    }
  };

  const inputStyle = {
    background: 'var(--bg-inset)', border: '1px solid var(--border-strong)', color: 'var(--text-primary)',
    borderRadius: 'var(--radius)', fontSize: '13px', padding: '5px 8px', outline: 'none', width: '100%',
  };

  const confidences = baselines.map(b => b.confidence).filter(v => typeof v === 'number' && Number.isFinite(v));
  const meanConfidence = confidences.length > 0 ? `${(confidences.reduce((a, b) => a + b, 0) / confidences.length * 100).toFixed(0)}%` : '—';
  const observedIpCount = new Set(baselines.map(b => b.asset_ip ?? b.ip).filter(Boolean)).size;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-heading)]">Baselines</h1>
          <p className="text-[11px] text-[var(--text-muted)] mt-0.5">Per-asset statistical learning, trust gate, and drift detection</p>
        </div>
        <div className="flex items-center gap-2">
          {learningStatus && (
            <span className="inline-block text-[10px] font-medium font-mono px-1.5 py-0.5 rounded-[2px]" style={statusStyle(learningStatus)}>{learningStatus}</span>
          )}
          <button onClick={() => { setLoading(true); loadData(); }} className="p-1.5 rounded transition-colors" style={{ color: 'var(--text-secondary)', background: 'var(--bg-elevated)', border: '1px solid var(--border-subtle)' }} title="Refresh baselines">
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded px-3 py-2 text-xs" style={{ background: 'rgba(239,68,68,0.08)', border: '1px solid rgba(239,68,68,0.2)', color: 'var(--color-threat)' }}>
          {error}
        </div>
      )}

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          { label: 'Learned Profiles', value: loading ? '—' : String(baselines.length) },
          { label: 'Concept Drifts', value: loading ? '—' : String(drifts.length) },
          { label: 'Mean Confidence', value: loading ? '—' : meanConfidence },
          { label: 'Observed Assets', value: loading ? '—' : String(observedIpCount) },
        ].map(kpi => (
          <div key={kpi.label} className="rounded px-3 py-2.5" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
            <div className="text-[11px] font-medium uppercase tracking-wider mb-1" style={{ color: 'var(--text-muted)' }}>{kpi.label}</div>
            <div className="text-lg font-semibold font-mono" style={{ color: 'var(--text-heading)' }}>{kpi.value}</div>
          </div>
        ))}
      </div>

      <div className="rounded overflow-hidden" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
        <div className="px-3 py-2" style={{ borderBottom: '1px solid var(--border-subtle)' }}>
          <span className="text-xs font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Per-Asset Learned Profiles</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead>
              <tr style={{ background: 'var(--bg-inset)', borderBottom: '1px solid var(--border-subtle)' }}>
                {['Asset IP', 'Hostname', 'Role', 'Criticality', 'Confidence', 'Observations', 'Services', 'Status'].map(h => (
                  <th key={h} className="px-3 py-2 text-[10px] font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="text-sm">
              {!loading && baselines.length === 0 && (
                <tr><td className="px-3 py-6 text-center text-xs text-[var(--text-muted)]" colSpan={8}>No learned profiles available</td></tr>
              )}
              {baselines.map((b, idx) => (
                <tr key={b.asset_ip ?? b.ip ?? `baseline-${idx}`} className="transition-colors" style={{ borderBottom: '1px solid var(--border-subtle)' }}
                  onMouseEnter={(e) => { e.currentTarget.style.background = 'var(--bg-elevated)'; }}
                  onMouseLeave={(e) => { e.currentTarget.style.background = 'transparent'; }}
                >
                  <td className="px-3 py-2 font-mono text-xs font-medium" style={{ color: 'var(--text-primary)' }}>{display(b.asset_ip ?? b.ip)}</td>
                  <td className="px-3 py-2 text-xs" style={{ color: 'var(--text-secondary)' }}>{display(b.hostname)}</td>
                  <td className="px-3 py-2 text-xs" style={{ color: 'var(--text-secondary)' }}>{display(b.role)}</td>
                  <td className="px-3 py-2"><span className="inline-block text-[10px] font-medium px-1.5 py-0.5 rounded-sm" style={critStyle(b.criticality)}>{display(b.criticality)}</span></td>
                  <td className="px-3 py-2 font-mono text-xs" style={{ color: 'var(--status-healthy)' }}>
                    {typeof b.confidence === 'number' && Number.isFinite(b.confidence) ? `${(b.confidence * 100).toFixed(0)}%` : '—'}
                  </td>
                  <td className="px-3 py-2 font-mono text-xs" style={{ color: 'var(--text-secondary)' }}>{display(b.sample_count)}</td>
                  <td className="px-3 py-2 font-mono text-[10px]" style={{ color: 'var(--text-muted)' }}>
                    {Array.isArray(b.normal_services) && b.normal_services.length > 0 ? b.normal_services.join(', ') : '—'}
                  </td>
                  <td className="px-3 py-2"><span className="inline-block text-[10px] font-medium px-1.5 py-0.5 rounded-sm" style={statusStyle(b.status)}>{display(b.status)}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div className="rounded p-3 space-y-3" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
          <div className="text-xs font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Trust Gate Evaluator</div>
          <div className="text-[11px]" style={{ color: 'var(--text-muted)' }}>Anti-poisoning gate for baseline training eligibility</div>
          <div className="space-y-2 rounded p-3" style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-subtle)' }}>
            <div>
              <label className="text-[11px] block mb-0.5" style={{ color: 'var(--text-muted)' }}>Anomaly Score (0-1)</label>
              <input type="number" step="0.05" min="0" max="1" value={trustGateSample.anomaly_score}
                onChange={(e) => setTrustGateSample({ ...trustGateSample, anomaly_score: e.target.value })} style={inputStyle} />
            </div>
            <div>
              <label className="text-[11px] block mb-0.5" style={{ color: 'var(--text-muted)' }}>Threat Score (0-100)</label>
              <input type="number" min="0" max="100" value={trustGateSample.threat_score}
                onChange={(e) => setTrustGateSample({ ...trustGateSample, threat_score: e.target.value })} style={inputStyle} />
            </div>
            <div>
              <label className="text-[11px] block mb-0.5" style={{ color: 'var(--text-muted)' }}>Behavior Stability (0-1)</label>
              <input type="number" step="0.05" min="0" max="1" value={trustGateSample.behavior_stability}
                onChange={(e) => setTrustGateSample({ ...trustGateSample, behavior_stability: e.target.value })} style={inputStyle} />
            </div>
            <div className="flex items-center gap-4 text-[11px]" style={{ color: 'var(--text-secondary)' }}>
              <label className="flex items-center gap-1.5 cursor-pointer">
                <input type="checkbox" checked={trustGateSample.is_quarantined}
                  onChange={(e) => setTrustGateSample({ ...trustGateSample, is_quarantined: e.target.checked })} />
                Quarantined
              </label>
              <label className="flex items-center gap-1.5 cursor-pointer">
                <input type="checkbox" checked={trustGateSample.is_malicious}
                  onChange={(e) => setTrustGateSample({ ...trustGateSample, is_malicious: e.target.checked })} />
                Known malicious
              </label>
            </div>
            <button
              onClick={testTrustGate}
              disabled={trustGateSample.anomaly_score === '' || trustGateSample.threat_score === ''}
              className="w-full py-1.5 text-xs font-medium rounded transition-colors disabled:opacity-50"
              style={{ background: 'var(--status-healthy)', color: '#fff' }}
            >
              Evaluate
            </button>
            {trustGateResult && (
              <div className="rounded p-2 text-xs" style={{
                background: trustGateResult.is_trusted ? 'rgba(34,197,94,0.08)' : 'rgba(239,68,68,0.08)',
                border: `1px solid ${trustGateResult.is_trusted ? 'rgba(34,197,94,0.2)' : 'rgba(239,68,68,0.2)'}`,
                color: trustGateResult.is_trusted ? '#4ade80' : '#f87171',
              }}>
                <div className="font-medium">Gate: {trustGateResult.gate_action ?? '—'}</div>
                <div>Eligible: {trustGateResult.is_trusted ? 'YES' : 'NO'}</div>
              </div>
            )}
          </div>
        </div>

        <div className="rounded p-3 space-y-3" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
          <div className="text-xs font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Concept Drifts</div>
          <div className="text-[11px]" style={{ color: 'var(--text-muted)' }}>Network changes observed in live telemetry</div>
          <div className="space-y-2">
            {drifts.length === 0 && (
              <div className="text-center py-6 text-xs" style={{ color: 'var(--text-muted)' }}>No drift events observed</div>
            )}
            {drifts.map((d, idx) => (
              <div key={`${d.asset_ip ?? ''}-${d.detected_at ?? idx}`} className="rounded p-2.5 space-y-1.5 text-xs" style={{ background: 'var(--bg-inset)', border: '1px solid rgba(234,179,8,0.15)' }}>
                <div className="flex justify-between items-start">
                  <span className="font-mono font-medium" style={{ color: 'var(--text-primary)' }}>{display(d.asset_ip)}</span>
                  <span className="inline-block text-[10px] font-medium px-1.5 py-0.5 rounded-sm" style={{ background: 'rgba(234,179,8,0.1)', color: '#facc15' }}>{display(d.drift_type)}</span>
                </div>
                <div style={{ color: 'var(--text-secondary)' }}>{display(d.details)}</div>
                <div className="flex justify-between items-center pt-1.5" style={{ borderTop: '1px solid var(--border-subtle)' }}>
                  <span style={{ color: 'var(--text-muted)' }}>Action: {display(d.action_required)}</span>
                  <span className="text-[10px] font-mono" style={{ color: 'var(--text-muted)' }}>{display(d.status)}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
