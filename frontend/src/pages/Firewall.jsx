import { useState, useEffect, useCallback } from 'react';
import { useSelector } from 'react-redux';
import { Plus, Search, Trash2 } from 'lucide-react';
import { fetchFirewallRules, addFirewallRule, deleteFirewallRule } from '../services/api';
import { selectIsViewer, selectRole } from '../store/slices/authSlice';
import Pagination from '../components/ui/Pagination';
import ExportMenu from '../components/ui/ExportMenu';
import RoleNotice from '../components/auth/RoleNotice';
import StatusBadge from '../components/ui/StatusBadge';
import EmptyState from '../components/ui/EmptyState';
import ConfirmButton from '../components/ui/ConfirmButton';
import RuleModal from '../components/firewall/RuleModal';
import { useToast } from '../components/ui/ToastProvider';

const normalizeRules = (data) => {
  if (Array.isArray(data?.rules) && data.rules.length > 0) {
    return data.rules.map((rule, idx) => ({
      rule_id: rule.rule_id || rule.id || `RULE-${idx}`,
      src: rule.src || 'ANY',
      port: rule.port ?? 'ANY',
      protocol: rule.protocol || 'ANY',
      direction: rule.direction || 'IN',
      action: rule.action || 'BLOCK',
      enabled: rule.enabled !== false,
      enforce_os: Boolean(rule.enforce_os),
      description: rule.description || '',
    }));
  }
  const fallback = [];
  (data?.blocked_ips || []).forEach((ip) => {
    fallback.push({ rule_id: null, src: ip, port: 'ANY', protocol: 'ANY', direction: 'IN', action: 'BLOCK', enabled: true, enforce_os: false, description: '' });
  });
  (data?.blocked_ports || []).forEach((port) => {
    fallback.push({ rule_id: null, src: 'ANY', port, protocol: 'ANY', direction: 'IN', action: 'BLOCK', enabled: true, enforce_os: false, description: '' });
  });
  return fallback;
};

export default function Firewall() {
  const role = useSelector(selectRole);
  const isViewer = useSelector(selectIsViewer);
  const { showToast } = useToast();
  const [rules, setRules] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [filterText, setFilterText] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const pageSize = 50;

  const loadRules = useCallback(async () => {
    try {
      const data = await fetchFirewallRules();
      setRules(normalizeRules(data));
      setError(null);
    } catch {
      setError('Unable to load firewall rules');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(loadRules, 0);
    return () => clearTimeout(timer);
  }, [loadRules]);

  const handleAddRule = async (payload) => {
    try {
      const res = await addFirewallRule(payload);
      setModalOpen(false);
      await loadRules();
      const osEnf = res?.os_enforcement;
      if (osEnf && !osEnf.ok) {
        showToast(`Rule saved in policy, OS sync failed: ${osEnf.message}`, 'warning');
      } else if (osEnf?.ok) {
        showToast('Rule saved and applied to OS firewall', 'success');
      } else {
        showToast('Firewall rule saved and hot-reloaded', 'success');
      }
    } catch (err) {
      const msg = err?.response?.data?.error || 'Unable to add firewall rule';
      showToast(msg, 'error');
    }
  };

  const handleDeleteRule = async (rule) => {
    const payload = rule.rule_id
      ? { rule_id: rule.rule_id }
      : {
          ...(rule.src && rule.src !== 'ANY' ? { src: rule.src } : {}),
          ...(rule.port && rule.port !== 'ANY' ? { port: rule.port } : {}),
        };
    try {
      await deleteFirewallRule(payload);
      await loadRules();
      showToast('Firewall rule deleted', 'success');
    } catch {
      showToast('Unable to delete firewall rule', 'error');
    }
  };

  const q = filterText.trim().toLowerCase();
  const filteredRules = rules.filter((r) =>
    !q || [r.rule_id, r.src, String(r.port), r.protocol, r.direction, r.action, r.description]
      .some((v) => String(v || '').toLowerCase().includes(q))
  );

  const startIndex = (currentPage - 1) * pageSize;
  const pagedRules = filteredRules.slice(startIndex, startIndex + pageSize);

  return (
    <div className="space-y-4">
      <div className="flex justify-between items-center gap-3">
        <div>
          <h1 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-heading)]">Firewall Rules</h1>
          <p className="text-[11px] text-[var(--text-muted)] mt-0.5">Dynamic CIDR, port, protocol, and directional policy with optional OS sync</p>
        </div>
        <div className="flex items-center gap-2">
          <ExportMenu
            filename="valaiaran-firewall-rules"
            data={filteredRules}
            currentPageData={pagedRules}
            columns={[
              { key: 'rule_id', label: 'Rule ID' },
              { key: 'src', label: 'Source' },
              { key: 'port', label: 'Port' },
              { key: 'protocol', label: 'Protocol' },
              { key: 'direction', label: 'Direction' },
              { key: 'action', label: 'Action' },
              { key: 'enforce_os', label: 'OS Sync' },
            ]}
          />
          {!isViewer && (
            <button
              type="button"
              onClick={() => setModalOpen(true)}
              className="flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded transition-colors"
              style={{ background: 'var(--color-primary)', color: '#fff' }}
            >
              <Plus size={14} /> Add Rule
            </button>
          )}
        </div>
      </div>

      <RoleNotice role={role} />

      {error && (
        <div className="rounded px-3 py-2 text-xs" style={{ background: 'rgba(239,68,68,0.08)', border: '1px solid rgba(239,68,68,0.2)', color: 'var(--color-threat)' }}>
          {error}
        </div>
      )}

      <div className="rounded overflow-hidden flex flex-col" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
        <div className="px-3 py-2 flex justify-between items-center" style={{ borderBottom: '1px solid var(--border-subtle)' }}>
          <div className="relative">
            <Search className="absolute left-2 top-1/2 -translate-y-1/2" size={13} style={{ color: 'var(--text-muted)' }} />
            <input
              type="text"
              value={filterText}
              onChange={(e) => { setFilterText(e.target.value); setCurrentPage(1); }}
              placeholder="Filter IP, CIDR, port, proto..."
              className="text-xs rounded pl-7 pr-2 py-1 outline-none font-mono"
              style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-strong)', color: 'var(--text-primary)', width: 230 }}
            />
          </div>
          <span className="text-[11px] font-mono text-[var(--text-muted)]">{filteredRules.length} rules</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead>
              <tr style={{ background: 'var(--bg-inset)', borderBottom: '1px solid var(--border-subtle)' }}>
                {['Rule ID', 'Source / CIDR', 'Port', 'Proto', 'Dir', 'Action', 'OS Sync', ''].map((h) => (
                  <th key={h} className="px-3 py-2 text-[10px] font-medium uppercase tracking-wider text-[var(--text-muted)]">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="text-xs font-mono">
              {loading && (
                <tr><td className="px-3 py-6 text-center text-xs font-sans text-[var(--text-muted)]" colSpan={8}>Loading...</td></tr>
              )}
              {!loading && filteredRules.length === 0 && (
                <tr><td colSpan={8}><EmptyState title="No firewall rules configured" detail="Add a CIDR, IP, or port rule to begin filtering" /></td></tr>
              )}
              {pagedRules.map((rule, idx) => (
                <tr
                  key={rule.rule_id || `${rule.src}-${rule.port}-${idx}`}
                  className="transition-colors"
                  style={{ borderBottom: '1px solid var(--border-subtle)' }}
                  onMouseEnter={(e) => { e.currentTarget.style.background = 'var(--bg-elevated)'; }}
                  onMouseLeave={(e) => { e.currentTarget.style.background = 'transparent'; }}
                >
                  <td className="px-3 py-2 text-[var(--text-muted)]">{rule.rule_id || '—'}</td>
                  <td className="px-3 py-2 text-[var(--text-primary)]">{rule.src}</td>
                  <td className="px-3 py-2 text-[var(--text-secondary)]">{String(rule.port)}</td>
                  <td className="px-3 py-2 text-[var(--text-secondary)]">{rule.protocol}</td>
                  <td className="px-3 py-2 text-[var(--text-secondary)]">{rule.direction}</td>
                  <td className="px-3 py-2"><StatusBadge value={rule.action} /></td>
                  <td className="px-3 py-2">
                    <span className="text-[10px] font-mono" style={{ color: rule.enforce_os ? 'var(--color-success)' : 'var(--text-muted)' }}>
                      {rule.enforce_os ? 'OS' : 'POLICY'}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-right">
                    {!isViewer && (
                      <ConfirmButton
                        confirmLabel="Delete?"
                        onConfirm={() => handleDeleteRule(rule)}
                        title="Delete rule"
                        className="inline-flex items-center gap-1 px-1.5 py-1 rounded text-[10px] font-sans"
                        style={{ color: 'var(--text-muted)' }}
                      >
                        <Trash2 size={13} />
                      </ConfirmButton>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <Pagination
          totalItems={filteredRules.length}
          currentPage={currentPage}
          pageSize={pageSize}
          onPageChange={setCurrentPage}
        />
      </div>

      {modalOpen && !isViewer && (
        <RuleModal onClose={() => setModalOpen(false)} onSave={handleAddRule} />
      )}
    </div>
  );
}
