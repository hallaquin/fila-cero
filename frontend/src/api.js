export class ApiError extends Error {
  constructor(message, status, body) {
    super(message);
    this.status = status;
    this.body = body;
  }
}

function errorMessage(body) {
  if (typeof body?.detail === "string") return body.detail;
  // FastAPI validation errors come as a list.
  if (Array.isArray(body?.detail)) return body.detail.map((d) => d.msg.replace(/^Value error, /, "")).join(". ");
  return "Ocurrió un error. Intenta de nuevo.";
}

async function request(path, options = {}) {
  let res;
  try {
    res = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      ...options,
      body: options.body ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError("Sin conexión con el servidor", 0);
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(errorMessage(body), res.status, body);
  return body;
}

export const api = {
  services: () => request("/api/services"),
  board: () => request("/api/board"),
  createTicket: (data) => request("/api/tickets", { method: "POST", body: data }),
  ticket: (id) => request(`/api/tickets/${id}`),
  notifications: (id) => request(`/api/tickets/${id}/notifications`),
  findTickets: (nationalId) => request(`/api/tickets?national_id=${encodeURIComponent(nationalId)}`),
  cancelTicket: (id) => request(`/api/tickets/${id}/cancel`, { method: "POST" }),
  counters: () => request("/api/counters"),
  counter: (id) => request(`/api/counters/${id}`),
  counterAction: (id, action) => request(`/api/counters/${id}/${action}`, { method: "POST" }),
};
