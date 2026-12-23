const TONES = {
  CRITICAL: { bg: 'rgba(239,68,68,0.14)', color: 'var(--color-threat)' },
  HIGH: { bg: 'rgba(245,158,11,0.14)', color: 'var(--color-warning)' },
  MEDIUM: { bg: 'rgba(245,158,11,0.10)', color: 'var(--color-warning)' },
  LOW: { bg: 'rgba(59,130,246,0.14)', color: 'var(--color-primary)' },
  BLOCK: { bg: 'rgba(239,68,68,0.14)', color: 'var(--color-threat)' },
  DENY: { bg: 'rgba(239,68,68,0.14)', color: 'var(--color-threat)' },
  ALLOW: { bg: 'rgba(16,185,129,0.14)', color: 'var(--color-success)' },
  OPEN: { bg: 'rgba(239,68,68,0.12)', color: 'var(--color-threat)' },
  ACKNOWLEDGED: { bg: 'rgba(245,158,11,0.12)', color: 'var(--color-warning)' },
  RESOLVED: { bg: 'rgba(16,185,129,0.12)', color: 'var(--color-success)' },
  HEALTHY: { bg: 'rgba(16,185,129,0.12)', color: 'var(--color-success)' },
  PRODUCTION: { bg: 'rgba(16,185,129,0.12)', color: 'var(--color-success)' },
  VALIDATED: { bg: 'rgba(245,158,11,0.12)', color: 'var(--color-warning)' },
  STABLE_READY: { bg: 'rgba(16,185,129,0.12)', color: 'var(--color-success)' },
  COLLECTING: { bg: 'rgba(245,158,11,0.12)', color: 'var(--color-warning)' },
  SHADOW: { bg: 'rgba(245,158,11,0.12)', color: 'var(--color-warning)' },
  APPROVAL: { bg: 'rgba(59,130,246,0.14)', color: 'var(--color-primary)' },
  AUTO: { bg: 'rgba(16,185,129,0.14)', color: 'var(--color-success)' },
  DEGRADED: { bg: 'rgba(245,158,11,0.12)', color: 'var(--color-warning)' },
  UNHEALTHY: { bg: 'rgba(239,68,68,0.14)', color: 'var(--color-threat)' },
  OFFLINE: { bg: 'rgba(239,68,68,0.14)', color: 'var(--color-threat)' },
  ELEVATED_RISK: { bg: 'rgba(245,158,11,0.12)', color: 'var(--color-warning)' },
  CRITICAL_RISK: { bg: 'rgba(239,68,68,0.14)', color: 'var(--color-threat)' },
};

export default function StatusBadge({ value, label, className = '' }) {
  const key = String(value ?? '').toUpperCase();
  const tone = TONES[key] || { bg: 'var(--bg-elevated)', color: 'var(--text-secondary)' };
  const text = label ?? (value === null || value === undefined || value === '' ? '—' : key);
  return (
    <span
      className={`inline-flex items-center font-mono text-[10px] font-medium px-1.5 py-0.5 rounded-[2px] tracking-wide whitespace-nowrap ${className}`}
      style={{ background: tone.bg, color: tone.color }}
    >
      {text}
    </span>
  );
}
