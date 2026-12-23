import { useCallback, useEffect, useState } from 'react';
import { useSelector } from 'react-redux';
import { Plus } from 'lucide-react';
import { addDeceptionDecoy, fetchDeception } from '../../services/api';
import { selectIsViewer } from '../../store/slices/authSlice';
import EmptyState from '../ui/EmptyState';
import StatusBadge from '../ui/StatusBadge';
import { useToast } from '../ui/ToastProvider';

const inputStyle = {
  background: 'var(--bg-inset)',
  border: '1px solid var(--border-strong)',
  color: 'var(--text-primary)',
  borderRadius: 'var(--radius)',
  fontSize: '12px',
  padding: '5px 8px',
  outline: 'none',
  width: '100%',
};

export default function DeceptionPanel() {
  const isViewer = useSelector(selectIsViewer);
  const { showToast } = useToast();
  const [decoys, setDecoys] = useState([]);
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({ ip: '', port: '', name: '', type: 'DECOY_SERVICE', action: 'QUARANTINE' });

  const load = useCallback(async () => {
    try {
      const data = await fetchDeception();
      setDecoys(Array.isArray(data?.decoys) ? data.decoys : []);
      setEvents(Array.isArray(data?.events) ? data.events : []);
    } catch {
      showToast('Unable to load deception decoys', 'error');
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    const t = setTimeout(load, 0);
    return () => clearTimeout(t);
  }, [load]);

  const handleAdd = async (e) => {
    e.preventDefault();
    if (!form.ip.trim()) return;
    try {
      const payload = { ip: form.ip.trim(), type: form.type, action: form.action };
      if (form.port.trim()) payload.port = Number(form.port.trim());
      if (form.name.trim()) payload.name = form.name.trim();
      await addDeceptionDecoy(payload);
      setForm({ ip: '', port: '', name: '', type: 'DECOY_SERVICE', action: 'QUARANTINE' });
      showToast('Honeypot decoy deployed', 'success');
      await load();
    } catch (err) {
      showToast(err?.response?.data?.error || 'Failed to deploy decoy', 'error');
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
      <div className="rounded p-3 space-y-3" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
        <div className="flex items-center justify-between">
          <div className="text-xs font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Active Decoys</div>
          <span className="text-[11px] font-mono" style={{ color: 'var(--text-muted)' }}>{decoys.length} configured</span>
        </div>

        {!isViewer && (
          <form onSubmit={handleAdd} className="grid grid-cols-2 gap-2 rounded p-2.5" style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-subtle)' }}>
            <input type="text" required value={form.ip} onChange={(e) => setForm({ ...form, ip: e.target.value })} placeholder="Decoy IP" style={{ ...inputStyle, fontFamily: 'var(--font-mono)' }} />
            <input type="number" min="1" max="65535" value={form.port} onChange={(e) => setForm({ ...form, port: e.target.value })} placeholder="Port (optional)" style={{ ...inputStyle, fontFamily: 'var(--font-mono)' }} />
            <input type="text" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Label (optional)" style={inputStyle} />
            <select value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })} style={inputStyle}>
              <option value="DECOY_SERVICE">DECOY_SERVICE</option>
              <option value="CANARY_ACCOUNT">CANARY_ACCOUNT</option>
            </select>
            <button type="submit" className="col-span-2 flex items-center justify-center gap-1 py-1.5 text-xs font-medium rounded" style={{ background: 'var(--accent)', color: '#fff' }}>
              <Plus size={12} /> Deploy Decoy
            </button>
          </form>
        )}

        <div className="space-y-1.5 max-h-64 overflow-y-auto">
          {loading && <div className="text-xs text-center py-4" style={{ color: 'var(--text-muted)' }}>Loading decoys...</div>}
          {!loading && decoys.length === 0 && <EmptyState title="No decoys deployed" detail="Any hit on a decoy triggers a high-confidence critical alert" />}
          {decoys.map((d, idx) => (
            <div key={`${d.ip}-${d.port}-${idx}`} className="rounded p-2.5 flex items-center justify-between text-xs" style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-subtle)' }}>
              <div>
                <div className="font-mono font-medium" style={{ color: 'var(--text-primary)' }}>
                  {d.ip}{d.port ? `:${d.port}` : ''} {d.name ? `· ${d.name}` : ''}
                </div>
                <div className="text-[11px] font-mono" style={{ color: 'var(--text-muted)' }}>
                  {d.type} · Hits: {d.hits ?? 0}
                </div>
              </div>
              <StatusBadge value={d.action || 'QUARANTINE'} />
            </div>
          ))}
        </div>
      </div>

      <div className="rounded p-3 space-y-3" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
        <div className="flex items-center justify-between">
          <div className="text-xs font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Decoy Interaction Events</div>
          <span className="text-[11px] font-mono" style={{ color: 'var(--text-muted)' }}>{events.length} hits</span>
        </div>
        <div className="space-y-1.5 max-h-80 overflow-y-auto">
          {events.length === 0 && <EmptyState title="No decoy interactions" detail="Observed probes against decoys appear here" />}
          {events.map((evt, idx) => (
            <div key={`${evt.timestamp}-${idx}`} className="rounded p-2.5 text-xs space-y-1" style={{ background: 'var(--bg-inset)', border: '1px solid rgba(239,68,68,0.2)' }}>
              <div className="flex items-center justify-between font-mono">
                <span style={{ color: 'var(--color-threat)' }}>{evt.source_ip}</span>
                <span className="text-[10px]" style={{ color: 'var(--text-muted)' }}>{evt.time_str}</span>
              </div>
              <div style={{ color: 'var(--text-secondary)' }}>
                Touched {evt.destination_ip} ({evt.decoy_type}) · Action: <span className="font-mono">{evt.recommended_action}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
