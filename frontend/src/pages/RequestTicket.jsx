import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { rememberTicket } from "../utils.js";
import PinInput from "../components/PinInput.jsx";
import DocumentInput, { EMPTY_DOCUMENT, toApiDocument } from "../components/DocumentInput.jsx";

const CONTACT_HINTS = {
  web: "",
  telegram: "Su chat ID de Telegram",
  email: "correo@ejemplo.com",
};

export default function RequestTicket() {
  const navigate = useNavigate();
  const [services, setServices] = useState([]);
  const [form, setForm] = useState({
    service_id: null, idDocument: EMPTY_DOCUMENT, name: "", pin: "", contact_channel: "web", contact: "",
  });
  const [error, setError] = useState(null);
  const [existingId, setExistingId] = useState(null);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    api.services().then(setServices).catch((e) => setError(e.message));
  }, []);

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError(null);
    setExistingId(null);
    setSending(true);
    try {
      const { idDocument, ...rest } = form;
      const ticket = await api.createTicket({ ...rest, ...toApiDocument(idDocument) });
      rememberTicket(ticket);
      navigate(`/turno/${ticket.id}`);
    } catch (err) {
      setError(err.message);
      if (err.status === 409) setExistingId(err.body.ticket_id); // only sent if the PIN matches
    } finally {
      setSending(false);
    }
  }

  return (
    <section>
      <h1>Pedir turno</h1>
      <form onSubmit={submit} className="card form">
        <fieldset>
          <legend>1. ¿Qué trámite va a realizar?</legend>
          <div className="service-grid">
            {services.map((s) => (
              <label key={s.id} className={`service-option ${form.service_id === s.id ? "selected" : ""}`}>
                <input
                  type="radio"
                  name="service"
                  checked={form.service_id === s.id}
                  onChange={() => setForm({ ...form, service_id: s.id })}
                />
                <span className="service-prefix">{s.prefix}</span>
                <span>
                  <strong>{s.name}</strong>
                  <small>{s.description}</small>
                  <small className="muted">{s.waiting} en espera</small>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <fieldset>
          <legend>2. Sus datos</legend>
          <DocumentInput value={form.idDocument} onChange={(idDocument) => setForm({ ...form, idDocument })} />
          <label>
            Nombre y apellido
            <input required minLength={2} value={form.name} onChange={update("name")} />
          </label>
          <PinInput label="Cree un PIN de 4 dígitos" value={form.pin} onChange={(pin) => setForm({ ...form, pin })} />
          <small className="muted">Lo necesitará para recuperar su turno desde otro teléfono.</small>
        </fieldset>

        <fieldset>
          <legend>3. ¿Cómo desea recibir el aviso?</legend>
          <div className="segmented">
            {[["web", "Solo en esta página"], ["telegram", "Telegram"], ["email", "Correo"]].map(([v, l]) => (
              <label key={v} className={form.contact_channel === v ? "selected" : ""}>
                <input
                  type="radio"
                  name="channel"
                  checked={form.contact_channel === v}
                  onChange={() => setForm({ ...form, contact_channel: v, contact: "" })}
                />
                {l}
              </label>
            ))}
          </div>
          {form.contact_channel !== "web" && (
            <input
              required
              type={form.contact_channel === "email" ? "email" : "text"}
              placeholder={CONTACT_HINTS[form.contact_channel]}
              value={form.contact}
              onChange={update("contact")}
            />
          )}
        </fieldset>

        {error && (
          <div className="alert alert-danger">
            {error}
            {existingId && <> · <Link to={`/turno/${existingId}`}>Ver mi turno</Link></>}
          </div>
        )}

        <button className="btn btn-primary btn-lg" disabled={!form.service_id || sending}>
          {sending ? "Generando…" : "Obtener turno"}
        </button>
      </form>
    </section>
  );
}
