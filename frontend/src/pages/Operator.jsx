import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { useLiveChannel } from "../useLiveChannel.js";
import { formatTime } from "../utils.js";
import ConnectionDot from "../components/ConnectionDot.jsx";

const COUNTER_KEY = "filacero.counter";

function storedCounter() {
  try {
    return Number(localStorage.getItem(COUNTER_KEY)) || null;
  } catch {
    return null;
  }
}

export default function Operator() {
  const [counters, setCounters] = useState([]);
  const [counterId, setCounterId] = useState(storedCounter);
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.counters().then(setCounters).catch((e) => setError(e.message));
  }, []);

  const load = useCallback(async () => {
    if (!counterId) return;
    try {
      setDetail(await api.counter(counterId));
    } catch (e) {
      setError(e.message);
    }
  }, [counterId]);

  useEffect(() => {
    setDetail(null);
    load();
  }, [load]);

  // Any change in the queue (new tickets, other counters) refreshes this panel.
  const connected = useLiveChannel(counterId ? "/ws/board" : null, { onMessage: load, poll: load });

  function selectCounter(id) {
    setCounterId(id);
    setError(null);
    try {
      localStorage.setItem(COUNTER_KEY, id);
    } catch {
      /* ignore */
    }
  }

  async function act(action) {
    setBusy(true);
    setError(null);
    try {
      setDetail(await api.counterAction(counterId, action));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const current = detail?.current;
  const waiting = detail?.queue.reduce((sum, s) => sum + s.waiting, 0) ?? 0;

  return (
    <section>
      <div className="row-between">
        <h1>Panel de taquilla</h1>
        {counterId && <ConnectionDot connected={connected} />}
      </div>

      <div className="segmented">
        {counters.map((c) => (
          <button key={c.id} className={c.id === counterId ? "selected" : ""} onClick={() => selectCounter(c.id)}>
            {c.name}
            <small>{c.services.map((s) => s.prefix).join(" · ")}</small>
          </button>
        ))}
      </div>

      {!counterId && <p className="muted">Selecciona tu taquilla para comenzar.</p>}

      {detail && (
        <div className="operator-grid">
          <div className="card current">
            <h2>Turno en atención</h2>
            {current ? (
              <>
                <div className="ticket-code">{current.code}</div>
                <p>
                  <strong>{current.name}</strong><br />
                  C.I. {current.national_id} · {current.service.name}<br />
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
                  <span>{s.name}</span>
                  <strong>{s.waiting}</strong>
                </li>
              ))}
            </ul>
            <p className="muted small">{waiting} {waiting === 1 ? "persona" : "personas"} en espera</p>
          </div>
        </div>
      )}

      {error && <div className="alert alert-danger">{error}</div>}
    </section>
  );
}
