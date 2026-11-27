import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api.js";
import { useLiveChannel } from "../useLiveChannel.js";
import { beep, formatTime, rememberTicket } from "../utils.js";
import StatusBadge from "../components/StatusBadge.jsx";
import ConnectionDot from "../components/ConnectionDot.jsx";
import PinAction from "../components/PinAction.jsx";

// What each change tells the citizen before asking for the PIN.
const ACTIONS = {
  hold: { title: "Voy tarde", confirm: "Sí, voy tarde", tone: "btn-primary",
          text: "Otros pasan delante mientras llega. Usted no pierde su lugar." },
  resume: { title: "Ya llegué", confirm: "Sí, ya llegué", tone: "btn-success",
            text: "Vuelve a la fila en su lugar." },
  cancel: { title: "Cancelar turno", confirm: "Sí, cancelar", tone: "btn-danger",
            text: "Pierde este turno. No se puede deshacer." },
};

const FINISHED = ["SERVED", "ABSENT", "CANCELLED"];

function alertUser(message) {
  beep(3);
  navigator.vibrate?.([300, 150, 300]);
  if ("Notification" in window && Notification.permission === "granted") {
    new Notification("Fila Cero", { body: message, icon: "/favicon.svg" });
  }
}

/** Own drawing of a clock, so the button is recognised at a glance. */
function ClockIcon() {
  return (
    <svg width="26" height="26" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor"
         strokeWidth="2.4" strokeLinecap="round">
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7 v5 l3.5 2" />
    </svg>
  );
}

export default function MyTicket() {
  const { id } = useParams();
  const [ticket, setTicket] = useState(null);
  const [notes, setNotes] = useState([]);
  const [toast, setToast] = useState(null);
  const [error, setError] = useState(null);
  const [asking, setAsking] = useState(null); // "hold", "resume", "cancel" or nothing
  const [notifPermission, setNotifPermission] = useState(
    "Notification" in window ? Notification.permission : "unsupported",
  );

  const load = useCallback(async () => {
    try {
      const [t, n] = await Promise.all([api.ticket(id), api.notifications(id)]);
      setTicket(t);
      setNotes(n);
      setError(null);
      rememberTicket(t);
    } catch (e) {
      setError(e.status === 404 ? "Este turno no existe." : e.message);
    }
  }, [id]);

  useEffect(() => { load(); }, [load]);

  const connected = useLiveChannel(`/ws/tickets/${id}`, {
    poll: load,
    onMessage: (msg) => {
      if (msg.type === "status") setTicket(msg.data);
      if (msg.type === "notification") {
        setNotes((prev) => [...prev, msg.data]);
        setToast(msg.data);
        alertUser(msg.data.message);
      }
    },
  });

  async function enableNotifications() {
    setNotifPermission(await Notification.requestPermission());
  }

  async function change(pin) {
    setTicket(await api.changeTicket(id, asking, pin));
    setToast(null); // an earlier "you are next" no longer applies
    setError(null);
    setAsking(null);
  }

  if (error && !ticket) {
    return (
      <section className="card">
        <p>{error}</p>
        <Link to="/consultar">Buscar mi turno con documento y PIN</Link>
      </section>
    );
  }
  if (!ticket) return <p className="muted">Cargando…</p>;

  const isCalled = ticket.status === "CALLED";
  const isQueued = ticket.status === "WAITING" || ticket.status === "UPCOMING";

  return (
    <section className="ticket-page">
      {toast && (
        <div className={`toast ${toast.kind === "UPCOMING" ? "toast-warning" : "toast-success"}`} role="alert">
          <span>{toast.message}</span>
          <button onClick={() => setToast(null)} aria-label="Cerrar">×</button>
        </div>
      )}

      <div className={`card ticket ${isCalled ? "ticket-called" : ""}`}>
        <div className="ticket-head">
          <span className="muted">{ticket.service.name}</span>
          <ConnectionDot connected={connected} />
        </div>
        <div className="ticket-code">{ticket.code}</div>
        {ticket.on_hold && isQueued
          ? <span className="badge badge-warning">En pausa</span>
          : <StatusBadge status={ticket.status} />}

        {isCalled && (
          <p className="ticket-callout">
            Diríjase a <strong>{ticket.counter_name}</strong>
            {ticket.times_called > 1 && <span className="muted"> (llamado {ticket.times_called} veces)</span>}
          </p>
        )}

        {isQueued && (
          <div className="stats">
            <div>
              <span className="stat-value">{ticket.people_ahead}</span>
              <span className="stat-label">{ticket.people_ahead === 1 ? "persona delante" : "personas delante"}</span>
            </div>
            <div>
              <span className="stat-value">~{ticket.estimated_wait_minutes}</span>
              <span className="stat-label">minutos de espera</span>
            </div>
            <div>
              <span className="stat-value">{ticket.now_serving ?? "—"}</span>
              <span className="stat-label">atendiendo ahora</span>
            </div>
          </div>
        )}

        {FINISHED.includes(ticket.status) && (
          <p className="muted">Este turno ya finalizó. <Link to="/solicitar">Pedir otro turno</Link></p>
        )}
      </div>

      {isQueued && ticket.on_hold && (
        <p className="alert alert-success" role="status">Su lugar está guardado. Cuando llegue, toque «Ya llegué».</p>
      )}
      {isQueued && !asking && (
        <div className="ticket-actions">
          {ticket.on_hold ? (
            <button className="btn btn-lg btn-success" onClick={() => setAsking("resume")}>Ya llegué</button>
          ) : (
            <button className="btn btn-lg btn-late" onClick={() => setAsking("hold")}><ClockIcon /> Voy tarde</button>
          )}
          <button className="btn btn-lg btn-cancel" onClick={() => setAsking("cancel")}>✕ Cancelar turno</button>
        </div>
      )}
      {isQueued && asking && (
        <PinAction key={asking} {...ACTIONS[asking]} onConfirm={change} onClose={() => setAsking(null)} />
      )}

      {isQueued && notifPermission === "default" && (
        <button className="btn" onClick={enableNotifications}>
          Activar notificaciones del navegador
        </button>
      )}

      <p className="muted small">
        Para volver a ver su turno use su cédula y PIN. Pedido a las {formatTime(ticket.created_at)}.
      </p>

      {notes.length > 0 && (
        <div className="card">
          <h2>Avisos</h2>
          <ul className="notes">
            {[...notes].reverse().map((n, i) => (
              <li key={i}><span className="muted">{formatTime(n.created_at)}</span> {n.message}</li>
            ))}
          </ul>
        </div>
      )}

    </section>
  );
}
