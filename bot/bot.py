#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Телеграм-бот «Пульт Экспертизы КТПП».

Что умеет:
  • уведомления о завершённых тестах (кто, какой тест, результат);
  • контроль сервера: API перестал отвечать / снова работает; перезапуски сторожем;
  • напоминания об оплате ВДС: когда последний раз оплачено и на какой срок — бот считает
    дату следующего платежа и пишет заранее (за 7, 3, 1 день, в день оплаты и при просрочке);
  • статистика платформы и последние результаты, итоги дня.

Только стандартная библиотека Python. Запуск:  python3 bot.py
Самопроверка без Телеграма:                 python3 bot.py --selftest
Проверка связи с Телеграмом и API:          python3 bot.py --check-api

Код разнесён по модулям пакета ktpp_bot/ (config, timeutil, store, portal, ui, handlers,
telegram, logs, app, selftest). Этот файл — точка входа и совместимый фасад: старые
обращения вида `bot.Store`, `bot.Config`, `bot.Bot` продолжают работать.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Публичные имена, на которые опираются тесты и скрипты обслуживания.
from datetime import date, datetime, timedelta, timezone  # noqa: E402,F401
from ktpp_bot.config import (  # noqa: E402,F401
    BASE_DIR, DIGEST_HOUR, HEALTH_EVERY, REMIND_DAYS, REMIND_HOUR, RESULTS_EVERY, SITE, TZ, Config, load_env,
)
from ktpp_bot.store import Store  # noqa: E402,F401
from ktpp_bot.timeutil import (  # noqa: E402,F401
    add_months, days_word, fmt, human_ago, human_left, months_word, now_local, parse_iso, parse_user_date, plural, today,
)
from ktpp_bot.portal import FakePortal, Portal, PortalError  # noqa: E402,F401
from ktpp_bot.ui import result_local_day  # noqa: E402,F401
from ktpp_bot.handlers import Bot  # noqa: E402,F401
from ktpp_bot.telegram import Tg  # noqa: E402,F401
from ktpp_bot.logs import setup_logging  # noqa: E402,F401
from ktpp_bot.selftest import selftest  # noqa: E402,F401
from ktpp_bot.app import check_api, main, run  # noqa: E402,F401

if __name__ == "__main__":
    sys.exit(main())
