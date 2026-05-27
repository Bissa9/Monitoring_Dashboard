import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

const TABS = ["Dashboard", "Devices", "Tools", "Logs"];

export default function App() {
  const [tab, setTab] = useState("Dashboard");
  const [summary, setSummary] = useState(null);
  const [devices, setDevices] = useState([]);
  const [logs, setLogs] = useState([]);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [toolResult, setToolResult] = useState(null);

  const [host, setHost] = useState("8.8.8.8");
  const [port, setPort] = useState("80");
  const [url, setUrl] = useState("https://google.com");

  const [newDevice, setNewDevice] = useState({
    name: "",
    host: "",
    check_type: "ping",
    port: "",
    url: "",
    interval_sec: 60,
  });

  const refresh = useCallback(async () => {
    setError(null);
    try {
      const [dash, devs, logData] = await Promise.all([
        api.dashboard(),
        api.devices(),
        api.logs(150),
      ]);
      setSummary(dash);
      setDevices(devs);
      setLogs(logData);
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, 15000);
    return () => clearInterval(id);
  }, [refresh]);

  async function runTool(fn) {
    setLoading(true);
    setToolResult(null);
    setError(null);
    try {
      const result = await fn();
      setToolResult(result);
      await refresh();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function addDevice(e) {
    e.preventDefault();
    setLoading(true);
    try {
      await api.createDevice({
        ...newDevice,
        port: newDevice.port ? parseInt(newDevice.port, 10) : null,
        interval_sec: parseInt(newDevice.interval_sec, 10) || 60,
      });
      setNewDevice({
        name: "",
        host: "",
        check_type: "ping",
        port: "",
        url: "",
        interval_sec: 60,
      });
      await refresh();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="app">
      <header>
        <h1>
          Bisas <span>Monitor</span>
        </h1>
        <button className="secondary" onClick={refresh} disabled={loading}>
          Refresh
        </button>
      </header>

      {error && <div className="error-banner">{error}</div>}

      <nav className="tabs">
        {TABS.map((t) => (
          <button
            key={t}
            className={tab === t ? "active" : ""}
            onClick={() => setTab(t)}
          >
            {t}
          </button>
        ))}
      </nav>

      {tab === "Dashboard" && summary && (
        <>
          <div className="stats">
            <div className="stat-card">
              <div className="label">Monitored devices</div>
              <div className="value">{summary.devices_monitored}</div>
            </div>
            <div className="stat-card">
              <div className="label">Total logs</div>
              <div className="value">{summary.total_logs}</div>
            </div>
            <div className="stat-card">
              <div className="label">Errors (1h)</div>
              <div
                className={`value ${summary.errors_last_hour ? "bad" : "ok"}`}
              >
                {summary.errors_last_hour}
              </div>
            </div>
            <div className="stat-card">
              <div className="label">SMTP alerts</div>
              <div
                className={`value ${summary.smtp_configured ? "ok" : "bad"}`}
              >
                {summary.smtp_configured ? "ON" : "OFF"}
              </div>
            </div>
          </div>

          <div className="panel">
            <h2>Recent metrics</h2>
            {summary.recent_metrics?.length ? (
              <table>
                <thead>
                  <tr>
                    <th>Time</th>
                    <th>Type</th>
                    <th>Host</th>
                    <th>Data</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.recent_metrics.map((m) => (
                    <tr key={m.id}>
                      <td>{formatTime(m.created_at)}</td>
                      <td>{m.metric_type}</td>
                      <td>{m.host}</td>
                      <td>
                        <code>{JSON.stringify(m.value ?? m.value_json)}</code>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="empty">
                No metrics yet — run a check or add a device.
              </p>
            )}
          </div>

          <div className="panel">
            <h2>Alert email</h2>
            <p style={{ color: "var(--muted)", marginTop: 0 }}>
              Configure SMTP in <code>.env</code>, then send a test alert.
            </p>
            <button
              onClick={() => runTool(() => api.testAlert())}
              disabled={loading}
            >
              Send test email
            </button>
          </div>
        </>
      )}

      {tab === "Devices" && (
        <>
          <div className="panel">
            <h2>Add monitored target</h2>
            <form onSubmit={addDevice}>
              <div className="form-row">
                <label>
                  Name
                  <input
                    value={newDevice.name}
                    onChange={(e) =>
                      setNewDevice({ ...newDevice, name: e.target.value })
                    }
                    placeholder="Google DNS"
                    required
                  />
                </label>
                <label>
                  Host / IP
                  <input
                    value={newDevice.host}
                    onChange={(e) =>
                      setNewDevice({ ...newDevice, host: e.target.value })
                    }
                    placeholder="8.8.8.8"
                    required
                  />
                </label>
                <label>
                  Check type
                  <select
                    value={newDevice.check_type}
                    onChange={(e) =>
                      setNewDevice({ ...newDevice, check_type: e.target.value })
                    }
                  >
                    <option value="ping">Ping (ICMP)</option>
                    <option value="latency">TCP latency</option>
                    <option value="http">HTTP uptime</option>
                    <option value="tcp">TCP port uptime</option>
                  </select>
                </label>
                <label>
                  Port (latency/tcp)
                  <input
                    value={newDevice.port}
                    onChange={(e) =>
                      setNewDevice({ ...newDevice, port: e.target.value })
                    }
                    placeholder="443"
                  />
                </label>
                <label>
                  URL (http)
                  <input
                    value={newDevice.url}
                    onChange={(e) =>
                      setNewDevice({ ...newDevice, url: e.target.value })
                    }
                    placeholder="https://example.com"
                  />
                </label>
                <label>
                  Interval (sec)
                  <input
                    type="number"
                    min={15}
                    value={newDevice.interval_sec}
                    onChange={(e) =>
                      setNewDevice({
                        ...newDevice,
                        interval_sec: e.target.value,
                      })
                    }
                  />
                </label>
              </div>
              <button type="submit" disabled={loading}>
                Add device
              </button>
            </form>
          </div>

          <div className="panel">
            <h2>Scheduled monitors</h2>
            {devices.length ? (
              <table>
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Host</th>
                    <th>Check</th>
                    <th>Interval</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {devices.map((d) => (
                    <tr key={d.id}>
                      <td>{d.name}</td>
                      <td>{d.host}</td>
                      <td>{d.check_type}</td>
                      <td>{d.interval_sec}s</td>
                      <td>
                        <button
                          className="danger"
                          onClick={async () => {
                            await api.deleteDevice(d.id);
                            refresh();
                          }}
                        >
                          Remove
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="empty">
                No devices — background checks run via APScheduler.
              </p>
            )}
          </div>
        </>
      )}

      {tab === "Tools" && (
        <div className="panel">
          <h2>On-demand checks</h2>
          <div className="form-row">
            <label>
              Host / IP
              <input value={host} onChange={(e) => setHost(e.target.value)} />
            </label>
            <label>
              Port
              <input value={port} onChange={(e) => setPort(e.target.value)} />
            </label>
            <label>
              URL (uptime)
              <input value={url} onChange={(e) => setUrl(e.target.value)} />
            </label>
          </div>
          <div className="actions">
            <button
              disabled={loading}
              onClick={() => runTool(() => api.ping(host))}
            >
              Ping
            </button>
            <button
              disabled={loading}
              onClick={() =>
                runTool(() => api.latency(host, parseInt(port, 10) || 80))
              }
            >
              Latency (TCP)
            </button>
            <button
              disabled={loading}
              onClick={() => runTool(() => api.uptime({ type: "http", url }))}
            >
              HTTP uptime
            </button>
            <button
              disabled={loading}
              onClick={() =>
                runTool(() =>
                  api.uptime({
                    type: "tcp",
                    host,
                    port: parseInt(port, 10) || 443,
                  }),
                )
              }
            >
              TCP uptime
            </button>
            <button
              className="secondary"
              disabled={loading}
              onClick={() => runTool(() => api.portScan(host))}
            >
              Port scan (common ports)
            </button>
          </div>

          {toolResult && (
            <div className="pre">{JSON.stringify(toolResult, null, 2)}</div>
          )}

          {toolResult?.results && (
            <table style={{ marginTop: "1rem" }}>
              <thead>
                <tr>
                  <th>Port</th>
                  <th>Status</th>
                  <th>Service</th>
                </tr>
              </thead>
              <tbody>
                {toolResult.results.map((r) => (
                  <tr key={r.port}>
                    <td>{r.port}</td>
                    <td>
                      <span className={`badge ${r.open ? "open" : "down"}`}>
                        {r.open ? "OPEN" : "closed"}
                      </span>
                    </td>
                    <td>{r.service_hint || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {toolResult?.reachable !== undefined && (
            <p style={{ marginTop: "1rem" }}>
              Reachable:{" "}
              <span className={`badge ${toolResult.reachable ? "up" : "down"}`}>
                {toolResult.reachable ? "YES" : "NO"}
              </span>
              {toolResult.latency_ms != null && (
                <> — {toolResult.latency_ms} ms avg</>
              )}
            </p>
          )}
        </div>
      )}

      {tab === "Logs" && (
        <div className="panel">
          <h2>Activity log</h2>
          <div className="log-list">
            {logs.length ? (
              logs.map((log) => (
                <div key={log.id} className={`log-item ${log.level}`}>
                  <span className="time">{formatTime(log.created_at)}</span>
                  <div>
                    <span className="level">[{log.level}]</span>{" "}
                    <strong>{log.source}</strong>: {log.message}
                    {log.details && (
                      <div style={{ color: "var(--muted)", marginTop: 4 }}>
                        {JSON.stringify(log.details)}
                      </div>
                    )}
                  </div>
                </div>
              ))
            ) : (
              <p className="empty">No logs yet.</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function formatTime(iso) {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}
