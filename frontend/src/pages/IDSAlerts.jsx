import { useState, useEffect, useCallback } from 'react';
import { useSelector } from 'react-redux';
import { Search } from 'lucide-react';
import { fetchAlerts, fetchDetectionInfo, blockIp, updateAlertStatus, postFeedback } from '../services/api';
import { selectIsViewer } from '../store/slices/authSlice';
import useSocketEvent from '../hooks/useSocketEvent';
import Pagination from '../components/ui/Pagination';
import ExportMenu from '../components/ui/ExportMenu';
import StatusBadge from '../components/ui/StatusBadge';
import EmptyState from '../components/ui/EmptyState';
import AlertDetailDrawer from '../components/alerts/AlertDetailDrawer';
import SuppressedTable from '../components/alerts/SuppressedTable';
import { useToast } from '../components/ui/ToastProvider';

export default function IDSAlerts() {
  const isViewer = useSelector(selectIsViewer);
  const { showToast } = useToast();
  const [tab, setTab] = useState('alerts');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [alerts, setAlerts] = useState([]);
  const [selectedAlert, setSelectedAlert] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [detectionInfo, setDetectionInfo] = useState(null);
  const [suppressed, setSuppressed] = useState([]);
  const pageSize = 50;

  const loadDetection = useCallback(async () => {
    try {
      const data = await fetchDetectionInfo();
      setDetectionInfo(data?.rule_pack ?? null);
      setSuppressed(Array.isArray(data?.suppressed) ? data.suppressed : []);
    } catch {
      setDetectionInfo(null);
    }
  }, []);

  const loadAlerts = useCallback(async () => {
    try {
      const data = await fetchAlerts();
      setAlerts(Array.isArray(data) ? data : []);
      setError(null);
    } catch {
      setError('Unable to load IDS alerts');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const t1 = setTimeout(loadAlerts, 0);
    const t2 = setTimeout(loadDetection, 0);
    const interval = setInterval(loadAlerts, 15000);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
      clearInterval(interval);
    };
  }, [loadAlerts, loadDetection]);

  useSocketEvent({
    alert: (newAlert) => setAlerts((prev) => [newAlert, ...prev]),
  });

  const handleStatusChange = async (alertId, status) => {
    try {
      await updateAlertStatus(alertId, status);
      setAlerts((prev) => prev.map((a) => (a.alert_id === alertId ? { ...a, status } : a)));
      setSelectedAlert((prev) => (prev?.alert_id === alertId ? { ...prev, status } : prev));
      showToast(`Alert ${alertId} marked ${status}`, 'success');
    } catch {
      showToast('Unable to update alert status', 'error');
    }
  };

  const handleFeedback = async (eventId, label) => {
    try {
      await postFeedback({ event_id: eventId, label, reason: 'Analyst triage feedback' });
      showToast(`Recorded ${label.replace('_', ' ')} feedback for ML`, 'success');
    } catch {
      showToast('Unable to record ML feedback', 'error');
    }
  };

  const handleBlockIp = async (payload) => {
    try {
      await blockIp(payload);
      showToast(`Block applied to ${payload.ip}`, 'success');
    } catch {
      showToast('Failed to apply block', 'error');
    }
  };

  const q = search.trim().toLowerCase();
  const filteredAlerts = [...alerts]
    .sort((a, b) => String(b.timestamp || b.event_time || '').localeCompare(String(a.timestamp || a.event_time || '')))
    .filter((a) => statusFilter === 'ALL' || String(a.status || 'OPEN').toUpperCase() === statusFilter)
    .filter((a) =>
      !q
      || a.src_ip?.includes(q)
      || a.attack?.toLowerCase().includes(q)
      || a.severity?.toLowerCase().includes(q)
      || a.rule_id?.toLowerCase().includes(q)
    );

  const startIndex = (currentPage - 1) * pageSize;
  const pagedAlerts = filteredAlerts.slice(startIndex, startIndex + pageSize);

  return (
    <div className="flex flex-col h-full space-y-3">
      {error && (
        <div className="rounded px-3 py-2 text-xs" style={{ background: 'rgba(239,68,68,0.08)', border: '1px solid rgba(239,68,68,0.2)', color: 'var(--color-threat)' }}>
          {error}
        </div>
      )}

      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h1 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-heading)]">IDS Alerts</h1>
          {detectionInfo && (
            <div className="text-[10px] font-mono mt-0.5" style={{ color: 'var(--text-muted)' }}>
              Pack v{detectionInfo.pack_version ?? '—'} · {detectionInfo.rule_count ?? '—'} rules · {detectionInfo.supported_rule_types?.length ?? '—'} rule types active
            </div>
          )}
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <div className="flex rounded p-0.5" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
            {[['alerts', `Alerts (${alerts.length})`], ['suppressed', `Suppressed (${suppressed.length})`]].map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => { setTab(key); if (key === 'suppressed') loadDetection(); }}
                className="px-2.5 py-1 text-[11px] font-mono rounded-[2px] transition-colors"
                style={{
                  background: tab === key ? 'var(--accent-muted)' : 'transparent',
                  color: tab === key ? 'var(--accent)' : 'var(--text-muted)',
                }}
              >
                {label}
              </button>
            ))}
          </div>

          {tab === 'alerts' && (
            <>
              <select
                value={statusFilter}
                onChange={(e) => { setStatusFilter(e.target.value); setCurrentPage(1); }}
                className="text-xs rounded px-2 py-1 outline-none font-mono"
                style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-strong)', color: 'var(--text-primary)' }}
              >
                {['ALL', 'OPEN', 'ACKNOWLEDGED', 'RESOLVED'].map((st) => <option key={st} value={st}>{st}</option>)}
              </select>
              <div className="relative">
                <Search className="absolute left-2 top-1/2 -translate-y-1/2" size={14} style={{ color: 'var(--text-muted)' }} />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => { setSearch(e.target.value); setCurrentPage(1); }}
                  placeholder="Search IP, rule, type..."
                  className="text-xs rounded pl-7 pr-2 py-1 outline-none font-mono"
                  style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-strong)', color: 'var(--text-primary)', width: 190 }}
                />
              </div>
              <ExportMenu
                filename="valaiaran-ids-alerts"
                data={filteredAlerts}
                currentPageData={pagedAlerts}
                columns={[
                  { key: 'alert_id', label: 'Alert ID' },
                  { key: 'timestamp', label: 'Timestamp' },
                  { key: 'src_ip', label: 'Source IP' },
                  { key: 'attack', label: 'Signature' },
                  { key: 'severity', label: 'Severity' },
                  { key: 'status', label: 'Status' },
                  { key: 'score', label: 'Score' },
                ]}
              />
            </>
          )}
        </div>
      </div>

      {tab === 'suppressed' ? (
        <SuppressedTable items={suppressed} />
      ) : (
        <div className="flex flex-1 gap-3 overflow-hidden">
          <div className="flex-1 rounded overflow-hidden flex flex-col" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
            <div className="overflow-auto flex-1">
              <table className="w-full text-left">
                <thead>
                  <tr className="sticky top-0" style={{ background: 'var(--bg-inset)', borderBottom: '1px solid var(--border-subtle)', zIndex: 1 }}>
                    {['Time', 'Severity', 'Source IP', 'Signature', 'Score', 'Status', 'Action'].map((h) => (
                      <th key={h} className="px-3 py-2 text-[10px] font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {loading && (
                    <tr><td className="px-3 py-6 text-center text-xs" style={{ color: 'var(--text-muted)' }} colSpan={7}>Loading alerts...</td></tr>
                  )}
                  {!loading && filteredAlerts.length === 0 && (
                    <tr><td colSpan={7}><EmptyState title="No alerts match filter" /></td></tr>
                  )}
                  {pagedAlerts.map((alert) => {
                    const isSelected = selectedAlert?.alert_id && selectedAlert.alert_id === alert.alert_id;
                    return (
                      <tr
                        key={alert.alert_id || `${alert.timestamp || ''}-${alert.attack || ''}`}
                        onClick={() => setSelectedAlert(alert)}
                        className="cursor-pointer transition-colors"
                        style={{
                          borderBottom: '1px solid var(--border-subtle)',
                          background: isSelected ? 'var(--accent-muted)' : 'transparent',
                          borderLeft: isSelected ? '2px solid var(--color-primary)' : '2px solid transparent',
                        }}
                        onMouseEnter={(e) => { if (!isSelected) e.currentTarget.style.background = 'var(--bg-elevated)'; }}
                        onMouseLeave={(e) => { if (!isSelected) e.currentTarget.style.background = 'transparent'; }}
                      >
                        <td className="px-3 py-2 font-mono text-xs" style={{ color: 'var(--text-muted)' }}>{alert.timestamp ?? '—'}</td>
                        <td className="px-3 py-2"><StatusBadge value={alert.severity} /></td>
                        <td className="px-3 py-2 font-mono text-xs font-medium" style={{ color: 'var(--color-threat)' }}>{alert.src_ip ?? '—'}</td>
                        <td className="px-3 py-2 text-xs" style={{ color: 'var(--text-primary)' }}>{alert.attack ?? '—'}</td>
                        <td className="px-3 py-2 font-mono text-xs" style={{ color: 'var(--color-warning)' }}>{alert.score ?? '—'}</td>
                        <td className="px-3 py-2"><StatusBadge value={alert.status || 'OPEN'} /></td>
                        <td className="px-3 py-2"><StatusBadge value={alert.action} /></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <Pagination totalItems={filteredAlerts.length} currentPage={currentPage} pageSize={pageSize} onPageChange={setCurrentPage} />
          </div>

          {selectedAlert && (
            <AlertDetailDrawer
              key={selectedAlert.alert_id || selectedAlert.timestamp}
              alert={selectedAlert}
              isViewer={isViewer}
              onClose={() => setSelectedAlert(null)}
              onStatusChange={handleStatusChange}
              onFeedback={handleFeedback}
              onBlock={handleBlockIp}
            />
          )}
        </div>
      )}
    </div>
  );
}
