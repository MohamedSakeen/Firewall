import { useEffect, useState } from 'react';
import { useSelector } from 'react-redux';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard, Activity, Shield, ShieldAlert, ShieldBan, Network,
  FileJson, ScrollText, Settings, Search, Server, ShieldCheck, Zap,
  Layers, Cpu, Eye, Menu, X
} from 'lucide-react';
import { fetchApprovals } from '../../services/api';
import { selectIsAdmin } from '../../store/slices/authSlice';

const navSections = [
  {
    label: 'MONITORING',
    items: [
      { path: '/dashboard', label: 'Overview', icon: LayoutDashboard },
      { path: '/traffic', label: 'Traffic', icon: Activity },
      { path: '/packets', label: 'Packet Inspector', icon: Network },
    ],
  },
  {
    label: 'DETECTION & RESPONSE',
    items: [
      { path: '/events', label: 'Security Events', icon: ShieldAlert },
      { path: '/ids', label: 'IDS Alerts', icon: ShieldAlert },
      { path: '/threat-hunt', label: 'Threat Hunt', icon: Search },
      { path: '/incidents', label: 'Incidents', icon: Layers },
    ],
  },
  {
    label: 'ENFORCEMENT',
    items: [
      { path: '/firewall', label: 'Firewall Rules', icon: Shield },
      { path: '/ips', label: 'IPS Actions', icon: ShieldBan },
      { path: '/adaptive-defense', label: 'Adaptive Defense', icon: ShieldCheck },
    ],
  },
  {
    label: 'INTELLIGENCE',
    items: [
      { path: '/behavior', label: 'Baselines', icon: Eye },
      { path: '/assets', label: 'Assets', icon: Server },
      { path: '/models', label: 'Model Health', icon: Zap },
      { path: '/simulator', label: 'Policy Simulator', icon: Cpu },
      { path: '/attack-graph', label: 'Attack Graph', icon: Network },
    ],
  },
  {
    label: 'SYSTEM',
    items: [
      { path: '/rules', label: 'Rules Manager', icon: FileJson },
      { path: '/logs', label: 'Logs', icon: ScrollText },
      { path: '/settings', label: 'Settings', icon: Settings },
    ],
  },
];

export default function Sidebar() {
  const [collapsed, setCollapsed] = useState(false);
  const isAdmin = useSelector(selectIsAdmin);
  const [pendingCount, setPendingCount] = useState(0);

  useEffect(() => {
    if (!isAdmin) return undefined;
    let mounted = true;
    const load = () => {
      fetchApprovals()
        .then((res) => { if (mounted) setPendingCount(Array.isArray(res?.approvals) ? res.approvals.length : 0); })
        .catch(() => {});
    };
    const init = setTimeout(load, 0);
    const interval = setInterval(load, 30000);
    return () => {
      mounted = false;
      clearTimeout(init);
      clearInterval(interval);
    };
  }, [isAdmin]);

  return (
    <div
      className="flex flex-col h-screen shrink-0 relative transition-all duration-200"
      style={{ width: collapsed ? 56 : 220, background: 'var(--bg-panel)', borderRight: '1px solid var(--border-subtle)' }}
    >
      <div className="flex items-center shrink-0 overflow-hidden" style={{ height: 44, padding: '0 16px', borderBottom: '1px solid var(--border-subtle)' }}>
        <button
          onClick={() => setCollapsed(!collapsed)}
          aria-label={collapsed ? 'Open navigation' : 'Close navigation'}
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          className="flex items-center justify-center w-6 h-6 rounded transition-colors shrink-0"
          style={{ color: 'var(--text-secondary)', background: 'transparent' }}
          onMouseEnter={(e) => { e.currentTarget.style.color = 'var(--text-primary)'; e.currentTarget.style.background = 'var(--bg-elevated)'; }}
          onMouseLeave={(e) => { e.currentTarget.style.color = 'var(--text-secondary)'; e.currentTarget.style.background = 'transparent'; }}
        >
          {collapsed ? <Menu size={16} /> : <X size={16} />}
        </button>
        {!collapsed && (
          <span className="ml-3 font-semibold text-sm tracking-wide whitespace-nowrap overflow-hidden text-ellipsis" style={{ color: 'var(--text-heading)' }}>
            ValaiAran
          </span>
        )}
      </div>

      <div className="flex-1 overflow-y-auto py-2" style={{ scrollbarWidth: 'thin' }}>
        {navSections.map((section) => (
          <div key={section.label} className="mb-1">
            {!collapsed && (
              <div className="px-4 pt-3 pb-1 text-[10px] font-semibold uppercase tracking-widest" style={{ color: 'var(--text-muted)' }}>
                {section.label}
              </div>
            )}
            {collapsed && <div className="pt-2" />}
            <nav className="space-y-0.5 px-2">
              {section.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.path}
                    to={item.path}
                    title={collapsed ? item.label : undefined}
                    className={`flex items-center rounded transition-colors ${collapsed ? 'justify-center px-0 py-2' : 'px-2.5 py-1.5'}`}
                    style={({ isActive }) => ({
                      background: isActive ? 'var(--accent-muted)' : 'transparent',
                      color: isActive ? 'var(--accent)' : 'var(--text-secondary)',
                      borderLeft: isActive ? '2px solid var(--accent)' : '2px solid transparent',
                      fontSize: '13px',
                    })}
                  >
                    <Icon size={16} className="shrink-0" style={{ marginRight: collapsed ? 0 : 8 }} />
                    {!collapsed && <span className="whitespace-nowrap truncate flex-1">{item.label}</span>}
                    {item.path === '/ips' && pendingCount > 0 && (
                      <span
                        className={`font-mono text-[9px] font-semibold rounded-sm ${collapsed ? 'absolute right-2' : 'ml-1 px-1 py-0.5'}`}
                        style={{ background: 'rgba(245,158,11,0.2)', color: 'var(--color-warning)' }}
                      >
                        {collapsed ? '•' : pendingCount}
                      </span>
                    )}
                  </NavLink>
                );
              })}
            </nav>
          </div>
        ))}
      </div>

      <div className="flex items-center shrink-0 overflow-hidden" style={{ height: 40, padding: '0 16px', borderTop: '1px solid var(--border-subtle)', color: 'var(--text-muted)', fontSize: '11px' }}>
        {!collapsed && <span className="whitespace-nowrap">{import.meta.env.VITE_APP_VERSION || 'dev'}</span>}
      </div>
    </div>
  );
}
