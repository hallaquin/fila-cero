import { Link } from "react-router-dom";
import { savedTickets } from "../utils.js";

export default function Home() {
  const saved = savedTickets();

  return (
    <section className="home">
      <h1>Haga su fila sin estar en la fila</h1>
      <p className="lead">
        Pida su turno desde el teléfono, siga el avance en tiempo real y reciba un aviso cuando
        esté por ser atendido.
      </p>

      <div className="home-actions">
        <Link to="/solicitar" className="btn btn-primary btn-lg">Pedir un turno</Link>
        <Link to="/consultar" className="btn btn-lg">Consultar mi turno</Link>
      </div>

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
