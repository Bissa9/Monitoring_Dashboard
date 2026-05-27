const API_BASE = import.meta.env.VITE_API_URL || "";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}

export const api = {
  dashboard: () => request("/api/dashboard"),
  devices: () => request("/api/devices"),
  createDevice: (body) =>
    request("/api/devices", { method: "POST", body: JSON.stringify(body) }),
  deleteDevice: (id) => request(`/api/devices/${id}`, { method: "DELETE" }),
  ping: (host) =>
    request("/api/check/ping", { method: "POST", body: JSON.stringify({ host }) }),
  latency: (host, port = 80) =>
    request("/api/check/latency", {
      method: "POST",
      body: JSON.stringify({ host, port }),
    }),
  uptime: (payload) =>
    request("/api/check/uptime", { method: "POST", body: JSON.stringify(payload) }),
  portScan: (host, ports) =>
    request("/api/check/portscan", {
      method: "POST",
      body: JSON.stringify({ host, ports }),
    }),
  logs: (limit = 200) => request(`/api/logs?limit=${limit}`),
  metrics: (limit = 100) => request(`/api/metrics?limit=${limit}`),
  testAlert: () =>
    request("/api/alerts/test", {
      method: "POST",
      body: JSON.stringify({}),
    }),
};
