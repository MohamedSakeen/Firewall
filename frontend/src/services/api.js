import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:5000/api',
  withCredentials: true,
});

export const UNAUTHORIZED_EVENT = 'auth:unauthorized';

const CSRF_METHODS = new Set(['post', 'put', 'patch', 'delete']);
let csrfToken = null;
let csrfRequest = null;

export async function fetchCsrfToken() {
  if (csrfToken) return csrfToken;
  if (!csrfRequest) {
    csrfRequest = api.get('/auth/csrf')
      .then((response) => {
        const token = response.data?.csrf_token;
        if (!token) throw new Error('CSRF token missing from response');
        csrfToken = token;
        return token;
      })
      .finally(() => { csrfRequest = null; });
  }
  return csrfRequest;
}

export function clearCsrfToken() {
  csrfToken = null;
}

api.interceptors.request.use(async (config) => {
  if (CSRF_METHODS.has((config.method || 'get').toLowerCase())) {
    config.headers['X-CSRFToken'] = await fetchCsrfToken();
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    // Auth endpoints handle their own failures (login/me/logout). Other 401s
    // notify the app, which routes to /login once; no redirect happens here.
    if (error.response?.status === 401 && !String(error.config?.url || '').startsWith('/auth/')) {
      clearCsrfToken();
      if (typeof window !== 'undefined') window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    }
    return Promise.reject(error);
  },
);

export const login = async (credentials) => {
  const { data } = await api.post('/auth/login', credentials);
  return data?.user ?? data ?? null;
};

export const logout = async () => {
  const { data } = await api.post('/auth/logout');
  return data;
};

export const fetchCurrentUser = async () => {
  const { data } = await api.get('/auth/me');
  return data?.user ?? data ?? null;
};

export const fetchAlerts = () => api.get('/alerts').then(r => r.data);
export const updateAlertStatus = (alertId, status) =>
  api.post(`/alerts/${encodeURIComponent(String(alertId))}/status`, { status }).then(r => r.data);
export const fetchRecentAlerts = () => api.get('/dashboard/alerts/recent').then(r => r.data);
export const fetchDashboardStats = () => api.get('/dashboard/stats').then(r => r.data);
export const fetchBlocked = () => api.get('/blocked').then(r => r.data);
export const blockIp = (payload) => api.post('/block', payload).then(r => r.data);
export const unblockIp = (payload) => {
  const input = typeof payload === 'string' ? { ip: payload } : (payload || {});
  const body = { ip: input.ip };
  const reason = typeof input.reason === 'string' ? input.reason.trim() : '';
  if (reason) body.reason = reason;
  return api.post('/unblock', body).then(r => r.data);
};
export const fetchTraffic = () => api.get('/traffic').then(r => r.data);
export const fetchTrafficSummary = () => api.get('/traffic/summary').then(r => r.data);
export const fetchLiveTraffic = () => api.get('/traffic/live').then(r => r.data);
export const fetchFirewallRules = () => api.get('/firewall/rules').then(r => r.data);
export const addFirewallRule = (ruleData) => api.post('/firewall/rules', ruleData).then(r => r.data);
export const deleteFirewallRule = (ruleData) => api.post('/firewall/rules/delete', ruleData).then(r => r.data);
export const fetchRules = (type) => api.get(`/rules/${type}`).then(r => r.data);
export const saveRule = (type, filename, data) => api.put(`/rules/${type}/${filename}`, data).then(r => r.data);
export const fetchLogs = () => api.get('/logs').then(r => r.data);
export const fetchHealth = () => api.get('/health').then(r => r.data);
export const fetchOpsHealth = () => api.get('/ops/health').then(r => r.data);
export const fetchOpsMetrics = () => api.get('/ops/metrics').then(r => r.data);
export const fetchDetectionInfo = () => api.get('/alerts/detection').then(r => r.data);

export const fetchSecurityEvents = (filters = {}) => api.get('/security-events', { params: filters }).then(r => r.data);
export const fetchSecurityEvent = (eventId) => api.get(`/security-events/${eventId}`).then(r => r.data);

export const fetchBaselines = () => api.get('/learning/baselines').then(r => r.data);
export const fetchDrift = () => api.get('/learning/drift').then(r => r.data);
export const fetchModels = () => api.get('/learning/models').then(r => r.data);
export const evaluateTrustGate = (payload) => api.post('/learning/trust-gate', payload).then(r => r.data);
export const fetchFeedback = () => api.get('/learning/feedback').then(r => r.data);
export const postFeedback = (feedbackData) => api.post('/learning/feedback', feedbackData).then(r => r.data);
export const retrainModels = (force = true) => api.post('/learning/retrain', { force }).then(r => r.data);

export const fetchIncidents = () => api.get('/incidents').then(r => r.data);
export const fetchIncidentGraph = (id) => api.get(`/incidents/${id}/graph`).then(r => r.data);
export const fetchIncidentTimeline = (id) => api.get(`/incidents/${id}/timeline`).then(r => r.data);
export const fetchIncidentPriorities = () => api.get('/incidents/priority').then(r => r.data);
export const predictIncidentNextStage = (id, payload) => api.post(`/incidents/${id}/predict`, payload).then(r => r.data);

export const simulatePolicy = (payload) => api.post('/simulation/simulate', payload).then(r => r.data);
export const counterfactualAnalysis = (payload) => api.post('/simulation/counterfactual', payload).then(r => r.data);
export const fetchResponseRecommendations = (payload) => api.post('/responses/recommendations', payload).then(r => r.data);
const ACTION_ID_PATTERN = /^[A-Za-z0-9_.:-]{1,128}$/;
const decisionBody = (reason) => {
  const cleaned = typeof reason === 'string' ? reason.trim() : '';
  return cleaned ? { reason: cleaned } : {};
};
const approvalPath = (actionId) => {
  const id = String(actionId ?? '').trim();
  if (!ACTION_ID_PATTERN.test(id)) throw new Error('Invalid action ID');
  return `/responses/approvals/${encodeURIComponent(id)}`;
};

export const fetchApprovals = () => api.get('/responses/approvals').then(r => r.data);
export const approvePendingAction = (actionId, reason) =>
  api.post(`${approvalPath(actionId)}/approve`, decisionBody(reason)).then(r => r.data);
export const rejectPendingAction = (actionId, reason) =>
  api.post(`${approvalPath(actionId)}/reject`, decisionBody(reason)).then(r => r.data);
export const fetchResponseActions = (limit = 100) =>
  api.get('/responses/actions', { params: { limit } }).then(r => r.data);

export const fetchShadowRules = () => api.get('/responses/shadow').then(r => r.data);
export const addShadowRule = (payload) => api.post('/responses/shadow', payload).then(r => r.data);
export const promoteShadowRule = (payload) => api.post('/responses/shadow/promote', payload).then(r => r.data);
export const verifyResponse = (payload) => api.post('/responses/verify', payload).then(r => r.data);
export const fetchDeception = () => api.get('/responses/deception').then(r => r.data);
export const addDeceptionDecoy = (payload) => api.post('/responses/deception', payload).then(r => r.data);
export const fetchResponseCounterfactual = (payload) => api.post('/responses/counterfactual', payload).then(r => r.data);

export const fetchAutonomyStatus = () => api.get('/autonomy/status').then(r => r.data);
export const setAutonomyLevel = (payload) => api.post('/autonomy/level', payload).then(r => r.data);
export const triggerKillSwitch = (payload) => api.post('/autonomy/kill-switch', payload).then(r => r.data);
export const resetKillSwitch = (payload) => api.post('/autonomy/reset', payload).then(r => r.data);
export const rollbackAction = (payload) => api.post('/autonomy/rollback', payload).then(r => r.data);

export const fetchPostureScore = () => api.get('/posture/score').then(r => r.data);
export const runReplayScenario = (payload) => api.post('/posture/replay', payload).then(r => r.data);

export const fetchAssets = () => api.get('/assets').then(r => r.data);
export const registerAsset = (payload) => api.post('/assets', payload).then(r => r.data);
export const fetchAssetRelationships = () => api.get('/assets/relationships').then(r => r.data);
export const registerAssetRelationship = (payload) => api.post('/assets/relationships', payload).then(r => r.data);

export const queryThreatHunt = (payload) => api.post('/threat-hunt/query', payload).then(r => r.data);

export default api;
