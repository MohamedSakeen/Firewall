import { useCallback, useEffect, useState } from 'react';
import { useSelector } from 'react-redux';
import { ArrowRight, Plus } from 'lucide-react';
import { fetchAssetRelationships, registerAssetRelationship } from '../../services/api';
import { selectIsViewer } from '../../store/slices/authSlice';
import EmptyState from '../ui/EmptyState';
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

export default function AssetRelationshipsPanel() {
  const isViewer = useSelector(selectIsViewer);
  const { showToast } = useToast();
  const [relationships, setRelationships] = useState([]);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({ source: '', target: '', relationship_type: 'communicates_with' });

  const load = useCallback(async () => {
    try {
      const data = await fetchAssetRelationships();
      setRelationships(Array.isArray(data?.relationships) ? data.relationships : []);
    } catch {
      showToast('Unable to load asset relationships', 'error');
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
    if (!form.source.trim() || !form.target.trim()) return;
    try {
      await registerAssetRelationship({
        source: form.source.trim(),
        target: form.target.trim(),
        relationship_type: form.relationship_type,
      });
      setForm({ source: '', target: '', relationship_type: 'communicates_with' });
      showToast('Asset relationship added', 'success');
      await load();
    } catch (err) {
      showToast(err?.response?.data?.message || 'Failed to add relationship', 'error');
    }
  };

  return (
    <div className="rounded p-3 space-y-3" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
      {!isViewer && (
        <form onSubmit={handleAdd} className="grid grid-cols-1 sm:grid-cols-[1fr_1fr_180px_auto] gap-2 rounded p-2.5" style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-subtle)' }}>
          <input type="text" required value={form.source} onChange={(e) => setForm({ ...form, source: e.target.value })} placeholder="Source IP" style={{ ...inputStyle, fontFamily: 'var(--font-mono)' }} />
          <input type="text" required value={form.target} onChange={(e) => setForm({ ...form, target: e.target.value })} placeholder="Target IP" style={{ ...inputStyle, fontFamily: 'var(--font-mono)' }} />
          <select value={form.relationship_type} onChange={(e) => setForm({ ...form, relationship_type: e.target.value })} style={inputStyle}>
            <option value="communicates_with">communicates_with</option>
            <option value="depends_on">depends_on</option>
            <option value="authenticates_to">authenticates_to</option>
            <option value="administers">administers</option>
          </select>
          <button type="submit" className="flex items-center justify-center gap-1 px-3 py-1.5 text-xs font-medium rounded" style={{ background: 'var(--color-primary)', color: '#fff' }}>
            <Plus size={12} /> Add
          </button>
        </form>
      )}

      <div className="space-y-1.5">
        {loading && <div className="text-xs text-center py-4" style={{ color: 'var(--text-muted)' }}>Loading relationships...</div>}
        {!loading && relationships.length === 0 && (
          <EmptyState title="No asset relationships mapped" detail="Link communicating or dependent hosts to enrich attack paths" />
        )}
        {relationships.map((rel, idx) => (
          <div key={`${rel.source}-${rel.target}-${idx}`} className="flex items-center gap-2 text-xs font-mono rounded px-3 py-2" style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-subtle)' }}>
            <span style={{ color: 'var(--color-primary)' }}>{rel.source ?? '—'}</span>
            <ArrowRight size={12} style={{ color: 'var(--text-muted)' }} />
            <span className="px-1.5 py-0.5 rounded-[2px] text-[10px]" style={{ background: 'var(--accent-muted)', color: 'var(--accent)' }}>{rel.relationship_type ?? '—'}</span>
            <ArrowRight size={12} style={{ color: 'var(--text-muted)' }} />
            <span style={{ color: 'var(--color-success)' }}>{rel.target ?? '—'}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
