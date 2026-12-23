import EmptyState from '../ui/EmptyState';

export default function SuppressedTable({ items }) {
  return (
    <div className="flex-1 rounded overflow-hidden flex flex-col" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
      <div className="overflow-auto flex-1">
        <table className="w-full text-left">
          <thead>
            <tr className="sticky top-0" style={{ background: 'var(--bg-inset)', borderBottom: '1px solid var(--border-subtle)', zIndex: 1 }}>
              {['Time', 'Source IP', 'Rule ID', 'Detector', 'Suppression Reason'].map((h) => (
                <th key={h} className="px-3 py-2 text-[10px] font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="font-mono text-xs">
            {items.length === 0 && (
              <tr><td colSpan={5}><EmptyState title="No suppressed detections" detail="Detections filtered by allow-list or rule suppression appear here" /></td></tr>
            )}
            {items.map((item, idx) => (
              <tr key={`${item.rule_id || ''}-${item.timestamp || idx}`} style={{ borderBottom: '1px solid var(--border-subtle)' }}>
                <td className="px-3 py-2" style={{ color: 'var(--text-muted)' }}>
                  {item.timestamp ? new Date(item.timestamp * 1000).toLocaleString() : '—'}
                </td>
                <td className="px-3 py-2" style={{ color: 'var(--text-primary)' }}>{item.src_ip ?? '—'}</td>
                <td className="px-3 py-2" style={{ color: 'var(--color-primary)' }}>{item.rule_id ?? '—'}</td>
                <td className="px-3 py-2" style={{ color: 'var(--text-secondary)' }}>{item.detector ?? '—'}</td>
                <td className="px-3 py-2" style={{ color: 'var(--color-warning)' }}>{item.reason ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
