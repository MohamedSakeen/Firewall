import { useState, useEffect, useCallback } from 'react';
import {
  fetchShadowRules, addShadowRule, promoteShadowRule, verifyResponse,
  fetchResponseRecommendations,
} from '../services/api';
import useSocketEvent from '../hooks/useSocketEvent';
import ConfirmButton from '../components/ui/ConfirmButton';
import EmptyState from '../components/ui/EmptyState';
import DeceptionPanel from '../components/defense/DeceptionPanel';
import ReplayPanel from '../components/defense/ReplayPanel';
import { useToast } from '../components/ui/ToastProvider';

const TABS = [
  ['policy', 'Policy & Shadow'],
  ['deception', 'Deception'],
  ['replay', 'Replay Lab'],
];

export default function AdaptiveDefense() {
  const { showToast } = useToast();
  const [activeTab, setActiveTab] = useState('policy');
  const [recommendations, setRecommendations] = useState(null);
  const [shadowRules, setShadowRules] = useState([]);
  const [shadowLoading, setShadowLoading] = useState(true);
  const [error, setError] = useState(null);
  const [verificationInput, setVerificationInput] = useState({ pps_before: '', pps_after: '', min_reduction_pct: '' });
  const [verificationResult, setVerificationResult] = useState(null);
  const [threatScore, setThreatScore] = useState('');
  const [criticality, setCriticality] = useState('');
  const [newShadowRule, setNewShadowRule] = useState({ rule_id: '', target_ip: '', target_port: '', action: 'BLOCK' });

  const loadShadowRules = useCallback(async () => {
    try {
      const data = await fetchShadowRules();
      setShadowRules(Array.isArray(data?.shadow_rules) ? data.shadow_rules : []);
      setError(null);
    } catch {
      setError('Unable to load shadow rules');
    } finally {
      setShadowLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(loadShadowRules, 0);
    return () => clearTimeout(timer);
  }, [loadShadowRules]);

  useSocketEvent({
    'response.recommended': loadShadowRules,
    'response.verified': loadShadowRules,
  });

  const getRecommendation = async () => {
    if (threatScore === '' || !criticality) return;
    try {
      const data = await fetchResponseRecommendations({
        threat_score: Number(threatScore),
        criticality,
        is_honeypot: false,
      });
      setRecommendations(data);
    } catch {
      setRecommendations(null);
      showToast('Failed to calculate recommendation', 'error');
    }
  };

  const handleAddShadowRule = async (e) => {
    e.preventDefault();
    const { rule_id, target_ip, target_port, action } = newShadowRule;
    if (!rule_id.trim() || !target_ip.trim() || !target_port.trim() || !action) return;
    try {
      await addShadowRule({ rule_id: rule_id.trim(), target_ip: target_ip.trim(), target_port: Number(target_port), action });
      setNewShadowRule({ rule_id: '', target_ip: '', target_port: '', action: 'BLOCK' });
      showToast(`Shadow rule ${rule_id.trim()} created`, 'success');
      await loadShadowRules();
    } catch {
      showToast('Unable to add shadow rule', 'error');
    }
  };

  const handlePromoteShadowRule = async (rule_id) => {
    if (!rule_id) return;
    try {
      await promoteShadowRule({ rule_id });
      showToast(`Shadow rule ${rule_id} promoted to active policy`, 'success');
      await loadShadowRules();
    } catch {
      showToast('Unable to promote shadow rule', 'error');
    }
  };

  const handleVerifyResponse = async () => {
    const { pps_before, pps_after, min_reduction_pct } = verificationInput;
    if (pps_before === '' || pps_after === '' || min_reduction_pct === '') return;
    try {
      const data = await verifyResponse({
        pps_before: Number(pps_before),
        pps_after: Number(pps_after),
        min_reduction_pct: Number(min_reduction_pct),
      });
      setVerificationResult(data);
    } catch {
      setVerificationResult(null);
      showToast('Verification failed', 'error');
    }
  };

  const inputStyle = {
    background: 'var(--bg-inset)', border: '1px solid var(--border-strong)', color: 'var(--text-primary)',
    borderRadius: 'var(--radius)', fontSize: '13px', padding: '5px 8px', outline: 'none', width: '100%',
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h1 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-heading)]">Adaptive Defense</h1>
          <p className="text-[11px] text-[var(--text-muted)] mt-0.5">Shadow rule evaluation, honeypot deception, verification, and forensic replay</p>
        </div>

        <div className="flex rounded p-0.5" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
          {TABS.map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setActiveTab(key)}
              className="px-3 py-1 text-[11px] font-medium rounded-[2px] transition-colors"
              style={{
                background: activeTab === key ? 'var(--accent-muted)' : 'transparent',
                color: activeTab === key ? 'var(--accent)' : 'var(--text-muted)',
              }}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="rounded px-3 py-2 text-xs" style={{ background: 'rgba(239,68,68,0.08)', border: '1px solid rgba(239,68,68,0.2)', color: 'var(--color-threat)' }}>
          {error}
        </div>
      )}

      {activeTab === 'deception' && <DeceptionPanel />}
      {activeTab === 'replay' && <ReplayPanel />}

      {activeTab === 'policy' && (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div className="rounded p-3 space-y-3" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
              <div className="text-xs font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Response Policy Calculator</div>
              <div className="space-y-2 rounded p-3" style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-subtle)' }}>
                <div>
                  <label className="text-[11px] block mb-0.5" style={{ color: 'var(--text-muted)' }}>Threat Score</label>
                  <input type="number" min="0" max="100" value={threatScore} onChange={(e) => setThreatScore(e.target.value)} placeholder="0–100" style={inputStyle} />
                </div>
                <div>
                  <label className="text-[11px] block mb-0.5" style={{ color: 'var(--text-muted)' }}>Asset Criticality</label>
                  <select value={criticality} onChange={(e) => setCriticality(e.target.value)} style={inputStyle}>
                    <option value="">Select criticality</option>
                    <option value="LOW">LOW</option><option value="MEDIUM">MEDIUM</option><option value="HIGH">HIGH</option><option value="CRITICAL">CRITICAL</option>
                  </select>
                </div>
                <button
                  type="button"
                  onClick={getRecommendation}
                  disabled={threatScore === '' || !criticality}
                  className="w-full py-1.5 text-xs font-medium rounded transition-colors disabled:opacity-50"
                  style={{ background: 'var(--accent)', color: '#fff' }}
                >
                  Calculate Recommendation
                </button>
                {recommendations && (
                  <div className="rounded p-2 text-xs space-y-1" style={{ background: 'var(--accent-muted)', border: '1px solid rgba(59,130,246,0.15)' }}>
                    <div className="flex justify-between"><span style={{ color: 'var(--text-muted)' }}>Recommended:</span><span className="font-mono font-medium" style={{ color: 'var(--accent)' }}>{recommendations.recommended_action ?? '—'}</span></div>
                    <div style={{ color: 'var(--text-secondary)' }}>{recommendations.reason ?? '—'}</div>
                  </div>
                )}
              </div>
            </div>

            <div className="rounded p-3 space-y-3" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
              <div className="flex justify-between items-center">
                <div className="text-xs font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Shadow Rules</div>
                <span className="text-[11px] font-mono" style={{ color: 'var(--text-muted)' }}>{shadowRules.length} rules</span>
              </div>
              <form onSubmit={handleAddShadowRule} className="grid grid-cols-2 gap-2">
                <input type="text" value={newShadowRule.rule_id} onChange={(e) => setNewShadowRule({ ...newShadowRule, rule_id: e.target.value })} placeholder="Rule ID" style={inputStyle} required />
                <input type="text" value={newShadowRule.target_ip} onChange={(e) => setNewShadowRule({ ...newShadowRule, target_ip: e.target.value })} placeholder="Target IP" style={{ ...inputStyle, fontFamily: 'var(--font-mono)' }} required />
                <input type="number" min="1" max="65535" value={newShadowRule.target_port} onChange={(e) => setNewShadowRule({ ...newShadowRule, target_port: e.target.value })} placeholder="Target port" style={inputStyle} required />
                <select value={newShadowRule.action} onChange={(e) => setNewShadowRule({ ...newShadowRule, action: e.target.value })} style={inputStyle}>
                  <option value="BLOCK">BLOCK</option><option value="RATE_LIMIT">RATE_LIMIT</option><option value="MONITOR">MONITOR</option>
                </select>
                <button type="submit" className="col-span-2 px-2.5 py-1.5 text-xs font-medium rounded" style={{ background: 'var(--status-warning)', color: '#000' }}>Add Shadow Rule</button>
              </form>
              <div className="space-y-1.5 max-h-48 overflow-y-auto">
                {shadowLoading && <div className="text-xs" style={{ color: 'var(--text-muted)' }}>Loading shadow rules...</div>}
                {!shadowLoading && shadowRules.length === 0 && (
                  <EmptyState title="No shadow rules configured" detail="Observe hit counts on live traffic before promoting to policy" />
                )}
                {shadowRules.map((rule, idx) => (
                  <div key={rule.rule_id ?? `shadow-${idx}`} className="rounded p-2 flex justify-between items-center text-xs" style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-subtle)' }}>
                    <div>
                      <div className="font-mono font-medium" style={{ color: 'var(--text-primary)' }}>{rule.rule_id ?? '—'}: {rule.target_ip ?? '—'}{rule.target_port ? `:${rule.target_port}` : ''}</div>
                      <div style={{ color: 'var(--text-muted)' }}>Hits: {rule.matches ?? 0} | Legit: {rule.legitimate_matches ?? 0} | {rule.mode ?? '—'}</div>
                    </div>
                    {rule.mode === 'SHADOW' && (
                      <ConfirmButton
                        label="Promote"
                        confirmLabel="Confirm?"
                        onConfirm={() => handlePromoteShadowRule(rule.rule_id)}
                        className="px-2 py-1 text-[11px] font-medium rounded"
                        style={{ background: 'var(--status-healthy)', color: '#fff' }}
                      />
                    )}
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="rounded p-3 space-y-3" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
            <div className="text-xs font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Response Verification</div>
            <div className="text-[11px]" style={{ color: 'var(--text-muted)' }}>Before/after throughput comparison for mitigation proof</div>
            <div className="grid grid-cols-1 md:grid-cols-4 gap-3 rounded p-3" style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-subtle)' }}>
              <div>
                <label className="text-[11px] block mb-0.5" style={{ color: 'var(--text-muted)' }}>Pre-Mitigation PPS</label>
                <input type="number" min="0" value={verificationInput.pps_before} onChange={(e) => setVerificationInput({ ...verificationInput, pps_before: e.target.value })} placeholder="Value" style={inputStyle} />
              </div>
              <div>
                <label className="text-[11px] block mb-0.5" style={{ color: 'var(--text-muted)' }}>Post-Mitigation PPS</label>
                <input type="number" min="0" value={verificationInput.pps_after} onChange={(e) => setVerificationInput({ ...verificationInput, pps_after: e.target.value })} placeholder="Value" style={inputStyle} />
              </div>
              <div>
                <label className="text-[11px] block mb-0.5" style={{ color: 'var(--text-muted)' }}>Min Reduction (%)</label>
                <input type="number" min="0" max="100" value={verificationInput.min_reduction_pct} onChange={(e) => setVerificationInput({ ...verificationInput, min_reduction_pct: e.target.value })} placeholder="Value" style={inputStyle} />
              </div>
              <div className="flex items-end">
                <button
                  type="button"
                  onClick={handleVerifyResponse}
                  disabled={Object.values(verificationInput).some((v) => v === '')}
                  className="w-full py-1.5 text-xs font-medium rounded disabled:opacity-50"
                  style={{ background: 'var(--status-healthy)', color: '#fff' }}
                >
                  Verify
                </button>
              </div>
            </div>
            {verificationResult && (
              <div className="rounded p-2.5 text-sm" style={{
                background: verificationResult.status === 'SUCCESS' ? 'rgba(34,197,94,0.08)' : 'rgba(239,68,68,0.08)',
                border: `1px solid ${verificationResult.status === 'SUCCESS' ? 'rgba(34,197,94,0.2)' : 'rgba(239,68,68,0.2)'}`,
                color: verificationResult.status === 'SUCCESS' ? '#4ade80' : '#f87171',
              }}>
                <div className="flex justify-between items-center mb-0.5">
                  <span className="font-medium text-xs">Outcome: {verificationResult.status ?? '—'}</span>
                  <span className="font-mono text-sm font-semibold">{verificationResult.effectiveness_pct ?? '—'}{verificationResult.effectiveness_pct !== undefined ? '%' : ''}</span>
                </div>
                <div className="text-xs" style={{ color: 'var(--text-secondary)' }}>{verificationResult.message ?? '—'}</div>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
