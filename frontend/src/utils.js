export const STATUS = {
  WAITING: { label: "En espera", tone: "neutral" },
  UPCOMING: { label: "Próximo", tone: "warning" },
  CALLED: { label: "En atención", tone: "success" },
  SERVED: { label: "Atendido", tone: "muted" },
  ABSENT: { label: "Ausente", tone: "danger" },
  CANCELLED: { label: "Cancelado", tone: "muted" },
};

const STORAGE_KEY = "filacero.tickets";

// Remember the citizen's tickets on this device so they can reopen them after losing connection.
export function rememberTicket(ticket) {
  const saved = savedTickets().filter((t) => t.id !== ticket.id);
  saved.unshift({ id: ticket.id, code: ticket.code, service: ticket.service.name });
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(saved.slice(0, 5)));
  } catch {
    /* storage unavailable (private mode) */
  }
}

export function savedTickets() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) || [];
  } catch {
    return [];
  }
}

export function formatTime(iso) {
  return iso ? new Date(iso).toLocaleTimeString("es-VE", { hour: "2-digit", minute: "2-digit" }) : "";
}

let audioCtx;
export function beep(times = 2) {
  try {
    audioCtx ??= new AudioContext();
    for (let i = 0; i < times; i++) {
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.frequency.value = 880;
      osc.connect(gain).connect(audioCtx.destination);
      const start = audioCtx.currentTime + i * 0.35;
      gain.gain.setValueAtTime(0.25, start);
      gain.gain.exponentialRampToValueAtTime(0.001, start + 0.3);
      osc.start(start);
      osc.stop(start + 0.3);
    }
  } catch {
    /* audio not available */
  }
}
