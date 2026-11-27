import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/filacero.db")

# How many tickets before being called the citizen gets the proximity alert.
ALERT_TICKETS_BEFORE = int(os.getenv("ALERT_TICKETS_BEFORE", "3"))

# Used for wait estimation until there is service history.
DEFAULT_SERVICE_MINUTES = float(os.getenv("DEFAULT_SERVICE_MINUTES", "5"))

# When set, notifications are also sent to citizens whose contact is a Telegram chat_id.
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

# "*" is acceptable here: auth uses a Bearer header, never cookies, and nginx serves the app
# and the API from one origin. Set CORS_ORIGINS to specific domains for a public deployment.
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]

# Initial operator access password (stored hashed on first start; the manager can change it).
OPERATOR_ACCESS_PASSWORD = os.getenv("OPERATOR_ACCESS_PASSWORD", "Taquilla2026!")
# Manager password, used only to change the operator access password.
MANAGER_PASSWORD = os.getenv("MANAGER_PASSWORD", "Encargado2026!")
SESSION_HOURS = float(os.getenv("SESSION_HOURS", "12"))

# Rate limits (per client IP)
# One generous limit: a counter or kiosk shares a single IP for many citizens.
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "300"))
WS_MAX_PER_IP = int(os.getenv("WS_MAX_PER_IP", "100"))
MAX_FAILED_LOGINS = int(os.getenv("MAX_FAILED_LOGINS", "5"))
LOGIN_LOCKOUT_MINUTES = int(os.getenv("LOGIN_LOCKOUT_MINUTES", "15"))
