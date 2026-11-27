import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";

const EMPTY = { manager: "", next: "", confirm: "" };

export default function Manager() {
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState(null);
  const [done, setDone] = useState(false);
  const [sending, setSending] = useState(false);

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError(null);
    setDone(false);
    if (form.next !== form.confirm) {
      setError("La nueva clave y su confirmación no coinciden");
      return;
    }
    setSending(true);
    try {
      await api.changeAccessPassword(form.manager, form.next);
      setDone(true);
      setForm(EMPTY);
    } catch (err) {
      setError(err.message);
      setForm({ ...form, manager: "" });
    } finally {
      setSending(false);
    }
  }

  return (
    <section className="narrow">
      <h1>Clave de acceso de operadores</h1>
      <p className="muted">
        Como encargado, defina la clave que usan los operadores para entrar al panel de taquilla.
        Al cambiarla se cierran todas las sesiones abiertas.
      </p>
      <form onSubmit={submit} className="card form">
        <label>
          Clave del encargado
          <input type="password" required autoComplete="current-password"
                 value={form.manager} onChange={update("manager")} />
        </label>
        <label>
          Nueva clave de acceso
          <input type="password" required minLength={8} maxLength={128} autoComplete="new-password"
                 value={form.next} onChange={update("next")} />
          <small className="muted">Mínimo 8 caracteres.</small>
        </label>
        <label>
          Confirmar nueva clave
          <input type="password" required minLength={8} maxLength={128} autoComplete="new-password"
                 value={form.confirm} onChange={update("confirm")} />
        </label>
        {error && <div className="alert alert-danger" role="alert">{error}</div>}
        {done && <div className="alert alert-success">Clave actualizada. Los operadores deben ingresar con la nueva clave.</div>}
        <button className="btn btn-primary btn-lg" disabled={sending}>
          {sending ? "Guardando…" : "Cambiar clave"}
        </button>
      </form>
      <p className="muted small"><Link to="/operador">Volver al acceso de operador</Link></p>
    </section>
  );
}
