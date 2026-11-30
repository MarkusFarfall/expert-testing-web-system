"""Конфигурация, константы и чтение bot.env."""

import os
from datetime import timedelta, timezone


try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("Europe/Kaliningrad")
except Exception:            # на всякий случай: Калининград — UTC+2 без переходов
    TZ = timezone(timedelta(hours=2))


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # папка bot/ (рядом с bot.py и bot.env)


SITE = "https://markusfarfall.github.io/expert-testing-web-system"


REMIND_DAYS = (7, 3, 1, 0)          # за сколько дней предупреждать


REMIND_HOUR = 10                    # час отправки напоминаний (местное время)


DIGEST_HOUR = 21                    # час отправки «итогов дня»


HEALTH_EVERY = 60                   # как часто проверять API, сек


RESULTS_EVERY = 60                  # как часто проверять новые результаты, сек


def load_env(path):
    cfg = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                cfg[key.strip()] = value.strip().strip('"').strip("'")
    return cfg


class Config:
    def __init__(self, env):
        self.token = env.get("TELEGRAM_TOKEN", "")
        self.owner = env.get("OWNER_CHAT", "")
        self.portal = env.get("PORTAL_URL", "https://212.193.5.193/portal").rstrip("/")
        self.password = env.get("PORTAL_PASSWORD", "")
        self.db_path = env.get("DB_PATH", os.path.join(BASE_DIR, "data", "bot.db"))
        self.watchdog_log = env.get("WATCHDOG_LOG", "/var/log/vds/watchdog.log")
        self.owner_code = env.get("OWNER_CODE", "")          # резервный вход в владельцы: /start <код>
        self.avatar = env.get("AVATAR", os.path.join(BASE_DIR, "bot-avatar.jpg"))
