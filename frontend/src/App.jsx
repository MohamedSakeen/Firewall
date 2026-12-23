import { Suspense, lazy, useEffect, useRef } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom';
import { UNAUTHORIZED_EVENT } from './services/api';
import { checkAuth, selectAuthStatus, sessionExpired } from './store/slices/authSlice';
import { ToastProvider } from './components/ui/ToastProvider';
import Sidebar from './components/layout/Sidebar';
import Topbar from './components/layout/Topbar';

const Login = lazy(() => import('./pages/Login'));
const Dashboard = lazy(() => import('./pages/Dashboard'));
const Firewall = lazy(() => import('./pages/Firewall'));
const IDSAlerts = lazy(() => import('./pages/IDSAlerts'));
const IPSActions = lazy(() => import('./pages/IPSActions'));
const PacketInspector = lazy(() => import('./pages/PacketInspector'));
const NetworkTraffic = lazy(() => import('./pages/NetworkTraffic'));
const RulesManager = lazy(() => import('./pages/RulesManager'));
const LogsViewer = lazy(() => import('./pages/LogsViewer'));
const Settings = lazy(() => import('./pages/Settings'));
const IncidentsView = lazy(() => import('./pages/IncidentsView'));
const AttackGraphView = lazy(() => import('./pages/AttackGraphView'));
const PolicySimulatorView = lazy(() => import('./pages/PolicySimulatorView'));
const BehaviorDashboard = lazy(() => import('./pages/BehaviorDashboard'));
const AdaptiveDefense = lazy(() => import('./pages/AdaptiveDefense'));
const ThreatHunt = lazy(() => import('./pages/ThreatHunt'));
const AssetInventory = lazy(() => import('./pages/AssetInventory'));
const ModelHealth = lazy(() => import('./pages/ModelHealth'));
const SecurityEventsView = lazy(() => import('./pages/SecurityEventsView'));

function SessionLoading({ label = 'Checking session…' }) {
  return (
    <div
      className="flex h-screen items-center justify-center"
      style={{ fontFamily: 'var(--font-sans)', background: 'var(--bg-app)', color: 'var(--text-primary)' }}
    >
      <div className="text-center">
        <div className="text-xs font-semibold uppercase tracking-widest" style={{ color: 'var(--accent)' }}>ValaiAran</div>
        <div className="mt-2 text-xs" style={{ color: 'var(--text-muted)' }}>{label}</div>
      </div>
    </div>
  );
}

function PageFallback() {
  return (
    <div className="space-y-3 animate-pulse">
      <div className="h-4 w-32 rounded" style={{ background: 'var(--bg-panel)' }} />
      <div className="h-32 w-full rounded" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }} />
    </div>
  );
}

function ProtectedRoute() {
  const status = useSelector(selectAuthStatus);
  const location = useLocation();
  if (status !== 'authenticated') return <Navigate to="/login" replace state={{ from: location }} />;
  return <Outlet />;
}

function ConsoleLayout() {
  return (
    <div className="flex h-screen overflow-hidden" style={{ fontFamily: 'var(--font-sans)', background: 'var(--bg-app)', color: 'var(--text-primary)' }}>
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden">
        <Topbar />
        <main className="flex-1 overflow-x-hidden overflow-y-auto p-4" style={{ background: 'var(--bg-app)' }}>
          <Suspense fallback={<PageFallback />}>
            <Outlet />
          </Suspense>
        </main>
      </div>
    </div>
  );
}

function App() {
  const dispatch = useDispatch();
  const status = useSelector(selectAuthStatus);
  const checked = useRef(false);

  useEffect(() => {
    if (checked.current) return;
    checked.current = true;
    dispatch(checkAuth());
  }, [dispatch]);

  useEffect(() => {
    const handleUnauthorized = () => dispatch(sessionExpired());
    window.addEventListener(UNAUTHORIZED_EVENT, handleUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, handleUnauthorized);
  }, [dispatch]);

  if (status === 'idle' || status === 'checking') return <SessionLoading />;

  return (
    <ToastProvider>
      <Suspense fallback={<SessionLoading label="Loading console…" />}>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route element={<ProtectedRoute />}>
            <Route element={<ConsoleLayout />}>
              <Route path="/" element={<Navigate to="/dashboard" replace />} />
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/events" element={<SecurityEventsView />} />
              <Route path="/behavior" element={<BehaviorDashboard />} />
              <Route path="/adaptive-defense" element={<AdaptiveDefense />} />
              <Route path="/threat-hunt" element={<ThreatHunt />} />
              <Route path="/incidents" element={<IncidentsView />} />
              <Route path="/attack-graph" element={<AttackGraphView />} />
              <Route path="/simulator" element={<PolicySimulatorView />} />
              <Route path="/assets" element={<AssetInventory />} />
              <Route path="/models" element={<ModelHealth />} />
              <Route path="/firewall" element={<Firewall />} />
              <Route path="/ids" element={<IDSAlerts />} />
              <Route path="/ips" element={<IPSActions />} />
              <Route path="/packets" element={<PacketInspector />} />
              <Route path="/traffic" element={<NetworkTraffic />} />
              <Route path="/rules" element={<RulesManager />} />
              <Route path="/logs" element={<LogsViewer />} />
              <Route path="/settings" element={<Settings />} />
            </Route>
          </Route>
          <Route path="*" element={<Navigate to={status === 'authenticated' ? '/dashboard' : '/login'} replace />} />
        </Routes>
      </Suspense>
    </ToastProvider>
  );
}

export default App;
