"""Запуск: основной цикл, проверка связи и точка входа."""

import os
import sys
import time
import urllib.error

from .config import BASE_DIR, Config, load_env
from .handlers import Bot
from .logs import setup_logging
from .portal import Portal
from .selftest import selftest
from .store import Store
from .telegram import Tg


def run(cfg, log):
    store = Store(cfg.db_path)
    portal = Portal(cfg.portal, cfg.password, log)
    bot = Bot(cfg, store, portal, log)
    tg = Tg(cfg.token, log)
    try:
        tg.setup_profile(cfg.avatar)
    except Exception as error:                             # noqa: BLE001
        log.warning("оформление профиля не применилось: %s", error)
    me = (tg.call("getMe") or {}).get("result") or {}
    if not me:
        raise RuntimeError("Телеграм не принял токен бота")
    log.info("бот запущен: @%s (%s)", me.get("username"), me.get("id"))
    offset = 0
    while True:
        try:
            tg.execute(bot.scheduler_step())
        except Exception as error:                          # noqa: BLE001
            log.warning("фоновая проверка: %s", error)
        try:
            payload = tg.call("getUpdates", {"offset": offset, "timeout": 25,
                                             "allowed_updates": ["message", "callback_query"]}, timeout=40)
            for update in payload.get("result") or []:
                offset = max(offset, int(update["update_id"]) + 1)
                try:
                    tg.execute(bot.on_update(update))
                except Exception as error:                  # noqa: BLE001
                    log.exception("обработка сообщения: %s", error)
        except urllib.error.HTTPError as error:
            log.warning("телеграм ответил %s: %s", error.code, error.read().decode(errors="replace")[:160])
            time.sleep(5)
        except Exception as error:                          # noqa: BLE001
            log.warning("сеть: %s", error)
            time.sleep(5)


def check_api(cfg):
    log = setup_logging()
    status = 0
    tg = Tg(cfg.token, log)
    try:
        me = tg.call("getMe")["result"]
        print(f"✓ Телеграм: бот @{me['username']} (id {me['id']}, имя «{me.get('first_name')}»)")
    except Exception as error:                              # noqa: BLE001
        print(f"✗ Телеграм: {error}"); status = 1
    try:
        tg.setup_profile()
        print("✓ Оформление бота: команды, описание и короткое описание заданы")
    except Exception as error:                              # noqa: BLE001
        print(f"✗ Оформление: {error}"); status = 1
    try:
        portal = Portal(cfg.portal, cfg.password, log)
        portal.login()
        overview = portal.overview()
        results = portal.results()
        print(f"✓ Портал: вошли администратором; вопросов {overview.get('questionCount')}, результатов {len(results)}")
    except Exception as error:                              # noqa: BLE001
        print(f"✗ Портал: {error}"); status = 1
    return status


def main():
    # Консоль Windows (cp1251) не умеет печатать ✓/✗ — принудительно UTF-8.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    arguments = sys.argv[1:]
    env = load_env(os.path.join(BASE_DIR, "bot.env"))
    cfg = Config(env)
    if "--selftest" in arguments:
        return selftest()
    if not cfg.token:
        print("Нет TELEGRAM_TOKEN в bot.env"); return 2
    if "--check-api" in arguments:
        return check_api(cfg)
    log = setup_logging("/var/log/vds/bot.log")
    log.info("запуск бота (портал: %s)", cfg.portal)
    while True:
        try:
            run(cfg, log)
        except Exception as error:                          # noqa: BLE001
            log.exception("падение в цикле: %s", error)
            time.sleep(10)
