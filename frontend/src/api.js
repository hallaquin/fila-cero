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
  // Only our own messages are in Spanish; the library's are replaced by a plain one.
  if (Array.isArray(body?.detail)) {
    const ours = body.detail.filter((d) => d.msg.startsWith("Value error, "));
    return ours.length
      ? ours.map((d) => d.msg.replace(/^Value error, /, "")).join(". ")
      : "Revise los datos que escribió.";
  }
  return "Ocurrió un error. Intente de nuevo.";
}

const SESSION_KEY = "filacero.session";

export const session = {
  get() {
    try {
      return JSON.parse(localStorage.getItem(SESSION_KEY));
    } catch {
      return null;
    }
  },
  set(value) {
    try {
      localStorage.setItem(SESSION_KEY, JSON.stringify(value));
    } catch {
      /* storage unavailable */
    }
  },
  clear() {
    try {
      localStorage.removeItem(SESSION_KEY);
    } catch {
      /* storage unavailable */
    }
  },
};

async function request(path, options = {}) {
  const headers = { "Content-Type": "application/json" };
  if (options.auth) headers.Authorization = `Bearer ${session.get()?.token}`;
  let res;
  try {
    res = await fetch(path, {
      method: options.method,
      headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError("Sin conexión con el servidor", 0);
  }
  const body = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(errorMessage(body), res.status, body);
  return body;
}

export const api = {
  services: () => request("/api/services"),
  board: () => request("/api/board"),
  createTicket: (data) => request("/api/tickets", { method: "POST", body: data }),
  ticket: (id) => request(`/api/tickets/${id}`),
  notifications: (id) => request(`/api/tickets/${id}/notifications`),
  findTickets: (data) => request("/api/tickets/lookup", { method: "POST", body: data }),
  // action: "hold" (running late), "resume" (arrived) or "cancel"; all ask for the PIN.
  changeTicket: (id, action, pin) => request(`/api/tickets/${id}/${action}`, { method: "POST", body: { pin } }),
  counters: () => request("/api/counters"),

  login: (counterId, password) =>
    request("/api/auth/login", { method: "POST", body: { counter_id: counterId, password } }),
  logout: () => request("/api/auth/logout", { method: "POST", auth: true }),
  changeAccessPassword: (managerPassword, newPassword) =>
    request("/api/auth/access-password", {
      method: "POST",
      body: { manager_password: managerPassword, new_password: newPassword },
    }),

  myCounter: () => request("/api/operator/counter", { auth: true }),
  operatorAction: (action) => request(`/api/operator/${action}`, { method: "POST", auth: true }),
};
