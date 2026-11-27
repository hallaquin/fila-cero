import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { useLiveChannel } from "../useLiveChannel.js";
import { savedTickets } from "../utils.js";

const STEPS = [
  ["Pida su turno", "Con su cédula."],
  ["Espere donde quiera", "Vea cuántos faltan."],
  ["Vaya cuando le avisen", "A la taquilla indicada."],
];

/** How many people are waiting for each service, updated as the queue changes. */
function QueueNow() {
  const [services, setServices] = useState([]);
  const load = () => api.services().then(setServices).catch(() => {});

  useEffect(() => { load(); }, []);
  useLiveChannel("/ws/board", {
    onMessage: (msg) => msg.type === "board" && setServices(msg.data.services),
    poll: load,
  });

  if (services.length === 0) return null;
  return (
    <div className="card">
      <h2>En espera ahora</h2>
      <ul className="queue-list">
        {services.map((s) => (
          <li key={s.id}>
            <span className="service-prefix">{s.prefix}</span>
            <span>{s.name}</span>
            <strong>{s.waiting}</strong>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function Home() {
  const saved = savedTickets();

  return (
    <section className="home">
      <h1>Haga su fila sin estar en la fila</h1>
      <p className="lead">
        Pida su turno. Nosotros le avisamos.
      </p>

      <div className="home-actions">
        <Link to="/solicitar" className="btn btn-primary btn-lg">Pedir un turno</Link>
        <Link to="/consultar" className="btn btn-lg">Consultar mi turno</Link>
      </div>

      <ol className="steps">
        {STEPS.map(([title, text], index) => (
          <li key={title} className="card">
            <span className="service-prefix">{index + 1}</span>
            <strong>{title}</strong>
            <span className="muted small">{text}</span>
          </li>
        ))}
      </ol>

      <QueueNow />

      {saved.length > 0 && (
        <div className="card">
          <h2>Sus turnos en este dispositivo</h2>
          <ul className="link-list">
            {saved.map((t) => (
              <li key={t.id}>
                <Link to={`/turno/${t.id}`}><strong>{t.code}</strong> · {t.service}</Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
