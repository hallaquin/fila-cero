import { useState } from "react";
import PinInput from "./PinInput.jsx";

/** Asks for the PIN before changing a ticket. `onConfirm` throws if the server refuses. */
export default function PinAction({ title, text, confirm, tone, onConfirm, onClose }) {
  const [pin, setPin] = useState("");
  const [error, setError] = useState(null);
  const [sending, setSending] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setError(null);
    setSending(true);
    try {
      await onConfirm(pin);
    } catch (err) {
      setError(err.message);
      setPin("");
      setSending(false);
    }
  }

  return (
    <form className="card pin-action" onSubmit={submit} aria-label={title}>
      <h2>{title}</h2>
      <p>{text}</p>
      <PinInput label="Escriba su PIN" value={pin} onChange={setPin} />
      {error && <div className="alert alert-danger" role="alert">{error}</div>}
      <div className="actions">
        <button className={`btn ${tone}`} disabled={sending || pin.length !== 4}>{confirm}</button>
        <button type="button" className="btn" onClick={onClose}>Volver</button>
      </div>
    </form>
  );
}
