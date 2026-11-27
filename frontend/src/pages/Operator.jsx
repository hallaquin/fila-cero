import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, session } from "../api.js";
import { useLiveChannel } from "../useLiveChannel.js";
import { formatTime } from "../utils.js";
import ConnectionDot from "../components/ConnectionDot.jsx";

function LoginForm({ onLogin }) {
  const [counters, setCounters] = useState([]);
  const [counterId, setCounterId] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    api.counters().then(setCounters).catch((e) => setError(e.message));
  }, []);

  async function submit(e) {
    e.preventDefault();
    setError(null);
    setSending(true);
    try {
      const s = await api.login(Number(counterId), password);
      session.set({ token: s.token, counter: s.counter, expires_at: s.expires_at });
      onLogin();
    } catch (err) {
      setError(err.message);
      setPassword("");
    } finally {
      setSending(false);
    }
  }

  return (
    <section className="narrow">
      <h1>Acceso de operador</h1>
      <form onSubmit={submit} className="card form">
        <label>
          Taquilla
          <select required value={counterId} onChange={(e) => setCounterId(e.target.value)}>
            <option value="" disabled>Seleccione su taquilla</option>
            {counters.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} — {c.services.map((s) => s.name).join(", ")}
              </option>
            ))}
          </select>
        </label>
        <label>
          Clave de acceso
          <input
            type="password"
            required
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </label>
        {error && <div className="alert alert-danger" role="alert">{error}</div>}
        <button className="btn btn-primary btn-lg" disabled={sending || !counterId}>
          {sending ? "Verificando…" : "Entrar"}
        </button>
      </form>
      <p className="muted small">
        ¿Es el encargado? <Link to="/encargado">Cambiar la clave de acceso</Link>
      </p>
    </section>
  );
}

function CounterPanel({ onLogout }) {
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const handleError = useCallback(
    (e) => {
      // Expired session or access password changed by the manager.
      if (e.status === 401) onLogout();
      else setError(e.message);
    },
    [onLogout],
  );

  const load = useCallback(async () => {
    try {
      setDetail(await api.myCounter());
    } catch (e) {
      handleError(e);
    }
  }, [handleError]);

  useEffect(() => { load(); }, [load]);

  // Any change in the queue (new tickets, other counters) refreshes this panel.
  const connected = useLiveChannel("/ws/board", { onMessage: load, poll: load });

  async function act(action) {
    setBusy(true);
    setError(null);
    try {
      setDetail(await api.operatorAction(action));
    } catch (e) {
      handleError(e);
    } finally {
      setBusy(false);
    }
  }

  async function logout() {
    await api.logout().catch(() => {});
    onLogout();
  }

  if (!detail) return <p className="muted">{error ?? "Cargando…"}</p>;

  const current = detail.current;
  const waiting = detail.queue.reduce((sum, s) => sum + s.waiting, 0);

  return (
    <section>
      <div className="row-between">
        <h1>{detail.counter.name}</h1>
        <span className="actions">
          <ConnectionDot connected={connected} />
          <button className="btn btn-sm" onClick={logout}>Cerrar sesión</button>
        </span>
      </div>

      <div className="operator-grid">
        <div className="card current">
          <h2>Turno en atención</h2>
          {current ? (
            <>
              <div className="ticket-code">{current.code}</div>
              <p>
                <strong>{current.name}</strong><br />
                {current.document_type === "RIF" ? "RIF" : "C.I."} {current.document_id} · {current.service.name}<br />
                <span className="muted">
                  Llamado a las {formatTime(current.called_at)}
                  {current.times_called > 1 && ` · ${current.times_called} llamados`}
                </span>
              </p>
              <div className="actions">
                <button className="btn btn-success" disabled={busy} onClick={() => act("serve")}>Atendido</button>
                <button className="btn" disabled={busy} onClick={() => act("recall")}>Re-llamar</button>
                <button className="btn btn-danger" disabled={busy} onClick={() => act("absent")}>Ausente</button>
              </div>
            </>
          ) : (
            <>
              <p className="muted">Sin turno en atención.</p>
              <button className="btn btn-primary btn-lg" disabled={busy || waiting === 0} onClick={() => act("call-next")}>
                Llamar siguiente
              </button>
            </>
          )}
        </div>

        <div className="card">
          <h2>Cola de esta taquilla</h2>
          <ul className="queue-list">
            {detail.queue.map((s) => (
              <li key={s.id}>
                <span className="service-prefix">{s.prefix}</span>
                <span>
                  {s.name}
                  {s.on_hold > 0 && <small className="muted"> · {s.on_hold} en pausa</small>}
                </span>
                <strong>{s.waiting}</strong>
              </li>
            ))}
          </ul>
          <p className="muted small">{waiting} {waiting === 1 ? "persona" : "personas"} en espera</p>
        </div>
      </div>

      {error && <div className="alert alert-danger" role="alert">{error}</div>}
    </section>
  );
}

export default function Operator() {
  const [loggedIn, setLoggedIn] = useState(() => Boolean(session.get()?.token));

  const logout = useCallback(() => {
    session.clear();
    setLoggedIn(false);
  }, []);

  return loggedIn ? <CounterPanel onLogout={logout} /> : <LoginForm onLogin={() => setLoggedIn(true)} />;
}
