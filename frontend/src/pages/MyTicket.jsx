import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api.js";
import { useLiveChannel } from "../useLiveChannel.js";
import { beep, formatTime, rememberTicket } from "../utils.js";
import StatusBadge from "../components/StatusBadge.jsx";
import ConnectionDot from "../components/ConnectionDot.jsx";

const FINISHED = ["SERVED", "ABSENT", "CANCELLED"];

function alertUser(message) {
  beep(3);
  navigator.vibrate?.([300, 150, 300]);
  if ("Notification" in window && Notification.permission === "granted") {
    new Notification("Fila Cero", { body: message, icon: "/favicon.svg" });
  }
}

export default function MyTicket() {
  const { id } = useParams();
  const [ticket, setTicket] = useState(null);
  const [notes, setNotes] = useState([]);
  const [toast, setToast] = useState(null);
  const [error, setError] = useState(null);
  const [confirmCancel, setConfirmCancel] = useState(false);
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

  async function cancel() {
    try {
      setTicket(await api.cancelTicket(id));
    } catch (e) {
      setError(e.message);
    } finally {
      setConfirmCancel(false);
    }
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
        <StatusBadge status={ticket.status} />

        {isCalled && (
          <p className="ticket-callout">
            Dirígete a <strong>{ticket.counter_name}</strong>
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

      {isQueued && notifPermission === "default" && (
        <button className="btn" onClick={enableNotifications}>
          Activar notificaciones del navegador
        </button>
      )}

      <p className="muted small">
        Guarda este enlace o recuerda tu documento y PIN: si pierdes la conexión puedes volver a abrirlo y
        verás el estado actualizado. Hora de solicitud: {formatTime(ticket.created_at)}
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

      {isQueued && !confirmCancel && (
        <button className="btn btn-link danger" onClick={() => setConfirmCancel(true)}>Cancelar turno</button>
      )}
      {confirmCancel && (
        <div className="alert alert-danger row-between">
          <span>¿Seguro que quieres cancelar tu turno?</span>
          <span className="actions">
            <button className="btn btn-danger" onClick={cancel}>Sí, cancelar</button>
            <button className="btn" onClick={() => setConfirmCancel(false)}>No</button>
          </span>
        </div>
      )}
    </section>
  );
}
