import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { useLiveChannel } from "../useLiveChannel.js";
import { beep } from "../utils.js";
import ConnectionDot from "../components/ConnectionDot.jsx";

function announce(call) {
  beep(2);
  if (!("speechSynthesis" in window)) return;
  const [prefix, number] = call.code.split("-");
  const text = `Turno ${prefix}, ${Number(number)}. ${call.counter_name}`;
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "es-ES";
  speechSynthesis.speak(u);
}

export default function Board() {
  const [board, setBoard] = useState(null);
  const [clock, setClock] = useState(new Date());
  const lastAnnounced = useRef(null);

  const apply = (data) => {
    const latest = data.recent_calls[0];
    const key = latest && `${latest.code}@${latest.called_at}`;
    // Announce new calls, but not the one already showing when the screen loads.
    if (lastAnnounced.current !== null && key && key !== lastAnnounced.current) announce(latest);
    lastAnnounced.current = key ?? "";
    setBoard(data);
  };

  useEffect(() => {
    api.board().then(apply).catch(() => {});
    const t = setInterval(() => setClock(new Date()), 1000);
    return () => clearInterval(t);
  }, []);

  const connected = useLiveChannel("/ws/board", {
    onMessage: (msg) => msg.type === "board" && apply(msg.data),
    poll: () => api.board().then(apply).catch(() => {}),
  });

  const [latest, ...previous] = board?.recent_calls ?? [];

  return (
    <div className="board">
      <header className="board-head">
        <span className="topbar-brand">
          <img src="/logo-gob-mincyt.png" alt="República Bolivariana de Venezuela · Ministerio del Poder Popular para Ciencia y Tecnología" className="gov-logo" />
          <span className="brand"><span className="brand-mark">0</span> Fila Cero</span>
        </span>
        <span className="board-clock">{clock.toLocaleTimeString("es-VE", { hour: "2-digit", minute: "2-digit" })}</span>
        <ConnectionDot connected={connected} />
      </header>

      <main className="board-body">
        <h1 className="sr-only">Pantalla de turnos</h1>
        <div className="board-latest" aria-live="assertive">
          {latest ? (
            <>
              <span className="board-label">Turno</span>
              <span className="board-code" key={latest.code + latest.called_at}>{latest.code}</span>
              <span className="board-counter">{latest.counter_name}</span>
              <span className="board-service">{latest.service_name}</span>
            </>
          ) : (
            <span className="board-label">Esperando el primer llamado…</span>
          )}
        </div>

        <div className="board-side">
          <h2>Últimos llamados</h2>
          <table>
            <thead><tr><th>Turno</th><th>Taquilla</th></tr></thead>
            <tbody>
              {previous.map((c) => (
                <tr key={c.code + c.called_at}><td>{c.code}</td><td>{c.counter_name}</td></tr>
              ))}
            </tbody>
          </table>
          <h2>En espera</h2>
          <ul className="queue-list">
            {board?.services.map((s) => (
              <li key={s.id}><span className="service-prefix">{s.prefix}</span><span>{s.name}</span><strong>{s.waiting}</strong></li>
            ))}
          </ul>
        </div>
      </main>
    </div>
  );
}
