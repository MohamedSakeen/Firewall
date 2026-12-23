import { useState, useEffect, useCallback } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { useNavigate } from 'react-router-dom';
import { LogOut, ShieldAlert } from 'lucide-react';
import { fetchOpsHealth } from '../../services/api';
import { logoutUser, selectRole, selectUser } from '../../store/slices/authSlice';
import useSocketEvent from '../../hooks/useSocketEvent';
import StatusBadge from '../ui/StatusBadge';

export default function Topbar() {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const user = useSelector(selectUser);
  const role = useSelector(selectRole);
  const [health, setHealth] = useState(null);
  const [isOnline, setIsOnline] = useState(null);
  const [loggingOut, setLoggingOut] = useState(false);

  const checkBackendHealth = useCallback(async () => {
    try {
      const data = await fetchOpsHealth();
      setHealth(data);
      setIsOnline(true);
    } catch {
      setIsOnline(false);
    }
  }, []);

  useEffect(() => {
    const init = setTimeout(checkBackendHealth, 0);
    const interval = setInterval(checkBackendHealth, 15000);
    return () => {
      clearTimeout(init);
      clearInterval(interval);
    };
  }, [checkBackendHealth]);

  useSocketEvent({
    'autonomy.kill_switch_triggered': () => checkBackendHealth(),
    'autonomy.reset': () => checkBackendHealth(),
  });

  const color = isOnline === null ? 'var(--status-warning)' : isOnline ? 'var(--status-healthy)' : 'var(--status-threat)';
  const responseMode = health?.response_mode ? String(health.response_mode).toUpperCase() : null;

  const handleLogout = async () => {
    setLoggingOut(true);
    await dispatch(logoutUser());
    navigate('/login', { replace: true });
  };

  return (
    <header
      className="flex items-center justify-between px-4 shrink-0"
      style={{ height: 44, background: 'var(--bg-panel)', borderBottom: '1px solid var(--border-subtle)' }}
    >
      <div className="flex items-center gap-3 min-w-0">
        <div className="flex items-center gap-2 shrink-0">
          <span className="inline-block w-1.5 h-1.5 rounded-full" style={{ background: color }} />
          <span className="text-xs font-mono font-medium" style={{ color }}>
            {isOnline === null ? 'CONNECTING…' : isOnline ? 'ENGINE ONLINE' : 'OFFLINE'}
          </span>
        </div>

        {health?.overall_status && (
          <StatusBadge value={health.overall_status} className="hidden sm:inline-flex" />
        )}

        {responseMode && (
          <button
            type="button"
            onClick={() => navigate('/settings')}
            title="Enforcement posture — click to manage in Settings"
            className="hidden md:inline-flex items-center gap-1 text-[10px] font-mono px-1.5 py-0.5 rounded-[2px] transition-opacity hover:opacity-80"
            style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-subtle)', color: 'var(--text-secondary)' }}
          >
            MODE: <span style={{ color: responseMode === 'AUTO' ? 'var(--color-success)' : responseMode === 'APPROVAL' ? 'var(--color-primary)' : 'var(--color-warning)' }}>{responseMode}</span>
          </button>
        )}

        {health?.kill_switch_active && (
          <button
            type="button"
            onClick={() => navigate('/settings')}
            className="inline-flex items-center gap-1 text-[10px] font-mono font-semibold px-1.5 py-0.5 rounded-[2px]"
            style={{ background: 'rgba(239,68,68,0.16)', color: 'var(--color-threat)', border: '1px solid rgba(239,68,68,0.35)' }}
          >
            <ShieldAlert size={11} /> KILL SWITCH
          </button>
        )}
      </div>

      <div className="flex items-center gap-3 shrink-0">
        {user && (
          <>
            <div className="flex items-center gap-2 text-xs" style={{ color: 'var(--text-secondary)' }}>
              <span className="font-medium hidden sm:inline" style={{ color: 'var(--text-primary)' }}>{user.username}</span>
              <span className="px-1.5 py-0.5 rounded text-[10px] font-mono uppercase tracking-wide" style={{ background: 'var(--accent-muted)', color: 'var(--accent)' }}>
                {role || '—'}
              </span>
            </div>
            {role === 'viewer' && (
              <span
                className="hidden lg:inline text-[10px] font-mono"
                title="View-only session: permissions enforced on the server."
                style={{ color: 'var(--text-muted)' }}
              >
                VIEW ONLY
              </span>
            )}
            <button
              type="button"
              onClick={handleLogout}
              disabled={loggingOut}
              className="flex items-center gap-1.5 px-2 py-1 rounded text-xs font-medium transition-colors disabled:opacity-50"
              style={{ color: 'var(--text-secondary)' }}
              onMouseEnter={(e) => { e.currentTarget.style.color = 'var(--text-primary)'; e.currentTarget.style.background = 'var(--bg-elevated)'; }}
              onMouseLeave={(e) => { e.currentTarget.style.color = 'var(--text-secondary)'; e.currentTarget.style.background = 'transparent'; }}
            >
              <LogOut size={14} /> {loggingOut ? 'Signing out…' : 'Logout'}
            </button>
          </>
        )}
      </div>
    </header>
  );
}
