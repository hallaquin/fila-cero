import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/filacero.db")

# How many tickets before being called the citizen gets the proximity alert.
ALERT_TICKETS_BEFORE = int(os.getenv("ALERT_TICKETS_BEFORE", "3"))

# Used for wait estimation until there is service history.
DEFAULT_SERVICE_MINUTES = float(os.getenv("DEFAULT_SERVICE_MINUTES", "5"))

# When set, notifications are also sent to citizens whose contact is a Telegram chat_id.
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
