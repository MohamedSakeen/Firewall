export default function EmptyState({ title = 'No data available', detail, action }) {
  return (
    <div className="py-8 px-4 text-center space-y-1.5">
      <div className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>{title}</div>
      {detail && <div className="text-[11px]" style={{ color: 'var(--text-muted)' }}>{detail}</div>}
      {action && <div className="pt-2">{action}</div>}
    </div>
  );
}
