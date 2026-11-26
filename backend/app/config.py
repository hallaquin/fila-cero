import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/filacero.db")

# How many tickets before being called the citizen gets the proximity alert.
ALERT_TICKETS_BEFORE = int(os.getenv("ALERT_TICKETS_BEFORE", "3"))

# Used for wait estimation until there is service history.
DEFAULT_SERVICE_MINUTES = float(os.getenv("DEFAULT_SERVICE_MINUTES", "5"))

# When set, notifications are also sent to citizens whose contact is a Telegram chat_id.
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]

# Initial operator access password (stored hashed on first start; the manager can change it).
OPERATOR_ACCESS_PASSWORD = os.getenv("OPERATOR_ACCESS_PASSWORD", "Taquilla2026!")
# Manager password, used only to change the operator access password.
MANAGER_PASSWORD = os.getenv("MANAGER_PASSWORD", "Encargado2026!")
SESSION_HOURS = float(os.getenv("SESSION_HOURS", "12"))
