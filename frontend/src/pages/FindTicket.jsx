import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { rememberTicket, savedTickets } from "../utils.js";
import StatusBadge from "../components/StatusBadge.jsx";

export default function FindTicket() {
  const [nationalId, setNationalId] = useState("");
  const [results, setResults] = useState(null);
  const [error, setError] = useState(null);
  const saved = savedTickets();

  async function search(e) {
    e.preventDefault();
    setError(null);
    try {
      const tickets = await api.findTickets(nationalId);
      tickets.forEach(rememberTicket);
      setResults(tickets);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section>
      <h1>Consultar mi turno</h1>
      <form onSubmit={search} className="card form inline-form">
        <label>
          Cédula de identidad
          <input inputMode="numeric" required minLength={5} value={nationalId}
                 onChange={(e) => setNationalId(e.target.value)} placeholder="12345678" />
        </label>
        <button className="btn btn-primary">Buscar</button>
      </form>

      {error && <div className="alert alert-danger">{error}</div>}

      {results && (
        <div className="card">
          {results.length === 0 ? (
            <p>No hay turnos activos para esta cédula. <Link to="/solicitar">Pedir un turno</Link></p>
          ) : (
            <ul className="link-list">
              {results.map((t) => (
                <li key={t.id}>
                  <Link to={`/turno/${t.id}`}>
                    <strong>{t.code}</strong> · {t.service.name} <StatusBadge status={t.status} />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {!results && saved.length > 0 && (
        <div className="card">
          <h2>Abiertos recientemente en este dispositivo</h2>
          <ul className="link-list">
            {saved.map((t) => (
              <li key={t.id}><Link to={`/turno/${t.id}`}><strong>{t.code}</strong> · {t.service}</Link></li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
