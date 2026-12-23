import { useState } from 'react';
import { X } from 'lucide-react';

const inputStyle = {
  background: 'var(--bg-inset)',
  border: '1px solid var(--border-strong)',
  color: 'var(--text-primary)',
  borderRadius: 'var(--radius)',
  fontSize: '13px',
  padding: '6px 10px',
  outline: 'none',
  width: '100%',
};

export default function RuleModal({ onClose, onSave }) {
  const [form, setForm] = useState({
    src: '',
    port: '',
    protocol: 'ANY',
    direction: 'IN',
    action: 'BLOCK',
    description: '',
    enforce_os: false,
  });
  const [submitting, setSubmitting] = useState(false);

  const canSubmit = Boolean(form.src.trim() || form.port.trim()) && !submitting;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!canSubmit) return;
    setSubmitting(true);
    const payload = {
      protocol: form.protocol,
      direction: form.direction,
      action: form.action,
      enforce_os: form.enforce_os,
    };
    if (form.src.trim()) payload.src = form.src.trim();
    if (form.port.trim()) payload.port = Number(form.port.trim());
    if (form.description.trim()) payload.description = form.description.trim();
    try {
      await onSave(payload);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ background: 'rgba(0,0,0,0.65)' }}>
      <div className="w-full max-w-md rounded overflow-hidden" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-strong)' }}>
        <form onSubmit={handleSubmit}>
          <div className="px-4 py-3 flex justify-between items-center" style={{ borderBottom: '1px solid var(--border-subtle)', background: 'var(--bg-inset)' }}>
            <span className="text-sm font-semibold text-[var(--text-heading)]">Add Firewall Rule</span>
            <button type="button" onClick={onClose} aria-label="Close modal" className="text-[var(--text-muted)] hover:text-[var(--text-primary)]"><X size={16} /></button>
          </div>
          <div className="p-4 space-y-3">
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label className="block text-[11px] font-medium mb-1 text-[var(--text-muted)]">Source IP / CIDR</label>
                <input
                  type="text"
                  value={form.src}
                  onChange={(e) => setForm({ ...form, src: e.target.value })}
                  placeholder="e.g. 203.0.113.0/24"
                  style={{ ...inputStyle, fontFamily: 'var(--font-mono)' }}
                />
              </div>
              <div>
                <label className="block text-[11px] font-medium mb-1 text-[var(--text-muted)]">Port (1–65535)</label>
                <input
                  type="number"
                  min="1"
                  max="65535"
                  value={form.port}
                  onChange={(e) => setForm({ ...form, port: e.target.value })}
                  placeholder="e.g. 22"
                  style={{ ...inputStyle, fontFamily: 'var(--font-mono)' }}
                />
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2.5">
              <div>
                <label className="block text-[11px] font-medium mb-1 text-[var(--text-muted)]">Protocol</label>
                <select value={form.protocol} onChange={(e) => setForm({ ...form, protocol: e.target.value })} style={inputStyle}>
                  <option value="ANY">ANY</option>
                  <option value="TCP">TCP</option>
                  <option value="UDP">UDP</option>
                  <option value="ICMP">ICMP</option>
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-medium mb-1 text-[var(--text-muted)]">Direction</label>
                <select value={form.direction} onChange={(e) => setForm({ ...form, direction: e.target.value })} style={inputStyle}>
                  <option value="IN">IN</option>
                  <option value="OUT">OUT</option>
                  <option value="BOTH">BOTH</option>
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-medium mb-1 text-[var(--text-muted)]">Action</label>
                <select value={form.action} onChange={(e) => setForm({ ...form, action: e.target.value })} style={inputStyle}>
                  <option value="BLOCK">BLOCK</option>
                  <option value="ALLOW">ALLOW</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-[11px] font-medium mb-1 text-[var(--text-muted)]">Description (optional)</label>
              <input
                type="text"
                maxLength={200}
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                placeholder="Reason or note"
                style={inputStyle}
              />
            </div>

            <label className="flex items-start gap-2 rounded p-2.5 cursor-pointer text-xs" style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-subtle)', color: 'var(--text-secondary)' }}>
              <input
                type="checkbox"
                className="mt-0.5"
                checked={form.enforce_os}
                onChange={(e) => setForm({ ...form, enforce_os: e.target.checked })}
              />
              <span>
                <span className="font-medium block" style={{ color: 'var(--text-primary)' }}>Sync to OS Firewall</span>
                <span className="text-[11px]" style={{ color: 'var(--text-muted)' }}>Applies via netsh (Windows) or iptables (Linux) when privileges allow.</span>
              </span>
            </label>

            <div className="text-[11px]" style={{ color: 'var(--text-muted)' }}>
              Provide a Source IP/CIDR, a Port, or both. Rules hot-reload immediately.
            </div>
          </div>
          <div className="px-4 py-3 flex justify-end gap-2" style={{ borderTop: '1px solid var(--border-subtle)', background: 'var(--bg-inset)' }}>
            <button type="button" onClick={onClose} className="px-3 py-1.5 text-xs font-medium rounded text-[var(--text-secondary)]">Cancel</button>
            <button
              type="submit"
              disabled={!canSubmit}
              className="px-3 py-1.5 text-xs font-medium rounded transition-colors disabled:opacity-50"
              style={{ background: 'var(--color-primary)', color: '#fff' }}
            >
              {submitting ? 'Saving…' : 'Save Rule'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
