"""Самопроверка логики без Телеграма и боевого API."""

import logging
from datetime import date, datetime

from .config import Config, TZ
from .handlers import Bot
from .logs import setup_logging
from .portal import FakePortal
from .store import Store
from .timeutil import add_months, fmt, today
from .ui import alerts_card, help_card, keyboard_menu, payment_card, payment_state, result_card, results_card, stats_card


def selftest():
    log = setup_logging()
    log.setLevel(logging.ERROR)
    errors = []

    def ok(condition, title):
        print(("  ✓ " if condition else "  ✗ ОШИБКА: ") + title)
        if not condition:
            errors.append(title)

    cfg = Config({"TELEGRAM_TOKEN": "x", "PORTAL_PASSWORD": "y", "OWNER_CODE": "selftest-bootstrap"})
    store = Store(":memory:")
    portal = FakePortal()
    bot = Bot(cfg, store, portal, log)

    def text_of(action):
        return action.get("text", "")

    print("1) Первый запуск и доступ")
    started = bot.on_update({"message": {"chat": {"id": 111}, "from": {"first_name": "Марк", "username": "markus"}, "text": "/start selftest-bootstrap"}})
    ok(len(started) == 1 and "владелец пульта" in text_of(started[0]), "/start с кодом настройки делает владельцем")
    ok(store.get("owner_chat") == "111", "владелец записан")
    stranger = bot.on_update({"message": {"chat": {"id": 222}, "from": {"first_name": "Гость", "username": "guest777"}, "text": "/start"}})
    texts = [text_of(a) for a in stranger]
    ok(any("Заявка отправлена" in t for t in texts), "посторонний получает ответ «заявка отправлена»")
    ok(any("Заявка на доступ" in t for t in texts), "владельцу уходит заявка с кнопками")
    ok(not bot.is_allowed(222, "guest777"), "до одобрения доступа нет")
    denied = bot.on_update({"message": {"chat": {"id": 222}, "from": {"username": "guest777"}, "text": "/stats"}})
    ok("Доступа нет" in text_of(denied[0]), "команды без доступа не работают")

    print("2) Доступ по @юзернейму")
    owner_allow = bot.on_update({"message": {"chat": {"id": 111}, "from": {"username": "markus"}, "text": "/allow @kollega notify"}})
    ok(any("добавлен" in text_of(a) for a in owner_allow), "владелец добавляет @kollega одной командой")
    row = bot.find_access(username="kollega")
    ok(row is not None and row.get("notify") is True and not row.get("id"), "запись создана до первого входа (id появится сам)")
    first_login = bot.on_update({"message": {"chat": {"id": 333}, "from": {"first_name": "Коллега", "username": "Kollega"}, "text": "/start"}})
    ok(any("Здравствуйте" in text_of(a) for a in first_login), "вход по юзернейму с любого аккаунта: доступ открыт")
    ok(str(bot.find_access(username="kollega").get("id")) == "333", "chat id запомнился автоматически")
    stats = bot.on_update({"message": {"chat": {"id": 333}, "from": {"username": "kollega"}, "text": "/stats"}})
    ok(any("Статистика" in text_of(a) for a in stats), "доверенный видит статистику")
    not_owner = bot.on_update({"message": {"chat": {"id": 333}, "from": {"username": "kollega"}, "text": "/allow @vrag"}})
    ok(any("только владелец" in text_of(a) for a in not_owner), "доверенный не управляет доступом")
    # переезд аккаунта: тот же юзернейм, новый id
    back_again = bot.on_update({"message": {"chat": {"id": 444}, "from": {"first_name": "Коллега «новый телефон»", "username": "kollega"}, "text": "/start"}})
    ok(not bot.is_allowed(444, "kollega") and str(bot.find_access(username="kollega").get("id")) == "333",
       "чужой ID с прежним username не перехватывает доступ")
    bot.on_update({"callback_query": {"id": "transfer", "message": {"chat": {"id": 111}, "message_id": 7}, "data": "ap:allow:444"}})
    ok(bot.is_allowed(444) and not bot.is_allowed(333), "перенос ID требует явного одобрения владельца")
    # одобрение заявки кнопкой
    approve = bot.on_update({"callback_query": {"id": "9", "message": {"chat": {"id": 111}, "message_id": 7}, "data": "ap:allow:222"}})
    ok(any("Доступ открыт" in text_of(a) for a in approve), "кнопка «Разрешить» открывает доступ заявителю")
    ok(bot.is_allowed(222, "guest777"), "заявитель допущен после одобрения")
    # отключение уведомлений и закрытие доступа
    bot.on_update({"callback_query": {"id": "10", "message": {"chat": {"id": 111}, "message_id": 7}, "data": "ac:bell:444"}})
    ok(bot.find_access(chat_id="444").get("notify") is False, "колокольчик выключает уведомления человеку")
    ok("444" not in bot.notify_ids() and "333" not in bot.notify_ids(), "рассылка учитывает настройку")
    bot.on_update({"callback_query": {"id": "11", "message": {"chat": {"id": 111}, "message_id": 7}, "data": "ac:del:444"}})
    ok(not bot.is_allowed(444, "kollega"), "кнопка ✖️ закрывает доступ")
    bot.on_update({"message": {"chat": {"id": 111}, "text": "/allow @vremenno"}})
    ok(bot.find_access(username="vremenno") is not None, "запись для проверки /deny создана")
    deny_owner = bot.on_update({"message": {"chat": {"id": 111}, "text": "/deny @vremenno"}})
    ok(any("закрыт" in text_of(a) for a in deny_owner) and bot.find_access(username="vremenno") is None, "команда /deny закрывает доступ по юзернейму")

    print("3) Раздел оплаты ВДС")
    menu = bot.on_update({"callback_query": {"id": "1", "message": {"chat": {"id": 111}, "message_id": 5}, "data": "m:pay"}})
    ok(any("Оплата ВДС" in text_of(a) for a in menu), "карточка оплаты открылась")
    bot.on_update({"callback_query": {"id": "2", "message": {"chat": {"id": 111}, "message_id": 5}, "data": "pay:set:today"}})
    ok(store.get("paid_on") == today().isoformat(), "«сегодня» записано как последняя оплата")
    card = bot.on_update({"callback_query": {"id": "3", "message": {"chat": {"id": 111}, "message_id": 5}, "data": "pay:term:3"}})
    ok(store.get("term_months") == "3", "срок 3 месяца записан")
    ok(any("Следующий платёж" in text_of(a) and fmt(add_months(today(), 3)) in text_of(a) for a in card),
       "дата следующего платежа посчитана (сегодня + 3 месяца)")
    bot.on_update({"callback_query": {"id": "4", "message": {"chat": {"id": 111}, "message_id": 5}, "data": "pay:dateinput"}})
    ok(store.get("pending:111") == "date", "бот ждёт дату")
    bad = bot.on_update({"message": {"chat": {"id": 111}, "text": "абракадабра"}})
    ok("Не разобрал дату" in text_of(bad[0]) and store.get("pending:111") == "date", "непонятная дата — подсказка и ожидание")
    good = bot.on_update({"message": {"chat": {"id": 111}, "text": "01.09.2026"}})
    ok(store.get("paid_on") == "2026-09-01" and store.get("pending:111") == "" and "Оплата ВДС" in text_of(good[0]),
       "дата из сообщения принята (01.09.2026)")
    bot.on_update({"callback_query": {"id": "5", "message": {"chat": {"id": 111}, "message_id": 5}, "data": "pay:dateinput"}})
    future = bot.on_update({"message": {"chat": {"id": 111}, "text": "01.01.2030"}})
    ok("в будущем" in text_of(future[0]), "будущая дата отклонена")
    ok(store.get("pending:111") == "date", "бот продолжает ждать верную дату")

    print("4) Расчёт напоминаний")
    store.set_json("access", [])                       # дальше проверяем логику, а не рассылку: получатель — владелец
    store.set("paid_on", "2026-10-01"); store.set("term_months", 1); store.set("reminders_on", "1")
    state = bot.settings()
    paid, months, due, left, total = payment_state(state)
    ok(due.isoformat() == "2026-11-01", f"01.10.2026 + 1 месяц = {due.isoformat()}")
    store.set("last_reminder", "")
    moment = datetime(2026, 10, 25, 10, 0, tzinfo=TZ)   # 25 октября: до платежа 7 дней
    store.set("last_reminder", "")
    reminders = bot.payment_step(moment)
    ok(len(reminders) == 1 and "через 7 дней" in text_of(reminders[0]), "напоминание за 7 дней")
    ok(bot.payment_step(moment) == [], "второй раз в тот же день не напоминает")
    moment = datetime(2026, 11, 1, 10, 0, tzinfo=TZ)
    store.set("last_reminder", "")
    ok("Сегодня день оплаты" in text_of(bot.payment_step(moment)[0]), "в день оплаты — отдельное сообщение")
    moment = datetime(2026, 11, 4, 10, 0, tzinfo=TZ)
    store.set("last_reminder", "")
    ok("просрочена на 3 дня" in text_of(bot.payment_step(moment)[0]), "просрочка: напоминание на 3-й день")
    moment = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)
    store.set("last_reminder", "")
    ok(bot.payment_step(moment) == [], "между просроченными напоминаниями — тишина")
    store.set("reminders_on", "0"); store.set("last_reminder", "")
    ok(bot.payment_step(datetime(2026, 11, 6, 10, 0, tzinfo=TZ)) == [], "выключенные напоминания молчат")
    store.set("reminders_on", "1")
    store.set("paid_on", "2026-08-31"); store.set("term_months", "1")
    ok(payment_state(bot.settings())[2].isoformat() == "2026-09-30", "конец месяца: 31.08 + 1 мес → 30.09")

    print("5) Уведомления о результатах")
    store.set("last_result_at", "")
    portal.data = [{"id": "a", "fullName": "Иванов Иван", "mode": "general", "percentage": 87, "correctCount": 13,
                    "total": 15, "finishedAt": "2026-10-13T10:00:00Z", "examName": "Постановление №719"}]
    bot.results_step()
    ok(bot.results_step() == [], "первый запуск просто запоминает, без спама")
    portal.data.append({"id": "b", "fullName": "Петрова Анна", "mode": "selective", "percentage": 60, "correctCount": 9,
                        "total": 15, "finishedAt": "2026-10-13T11:30:00Z", "examName": "Экспертиза"})
    fresh = bot.results_step()
    ok(len(fresh) == 1 and "Тест завершён" in text_of(fresh[0]) and "60%" in text_of(fresh[0]) and "Петрова Анна" in text_of(fresh[0]),
       "карточка о новом результате пришла один раз")
    ok(bot.results_step() == [], "повторных уведомлений нет")

    print("6) Контроль сервера")
    store.set("alerts_server", "1")
    portal.ok = False
    first_fail = bot.health_step(); second_fail = bot.health_step()
    ok(first_fail == [] and len(second_fail) == 1 and "не отвечает" in text_of(second_fail[0]), "два сбоя подряд → предупреждение")
    ok(bot.health_step() == [], "повторно не сыплет сообщениями, пока лежит")
    portal.ok = True
    recovered = bot.health_step()
    ok(len(recovered) == 1 and "снова работает" in text_of(recovered[0]), "сообщение о восстановлении")

    print("7) Итоги дня")
    store.set("alerts_digest", "1")
    digest = bot.digest_step(datetime(2026, 10, 13, 21, 30, tzinfo=TZ))
    ok(len(digest) == 1 and "Итоги дня" in text_of(digest[0]) and "2" in text_of(digest[0]), "итоги дня пришли")
    ok(bot.digest_step(datetime(2026, 10, 13, 22, 0, tzinfo=TZ)) == [], "итоги дня не дублируются")
    ok(bot.digest_step(datetime(2026, 10, 14, 12, 0, tzinfo=TZ)) == [], "днём итогов дня нет")

    print("8) Оформление карточек")
    store.set("paid_on", "2026-10-01"); store.set("term_months", "1")
    card = payment_card(bot.settings())
    ok("█" in card and "💠" in card and fmt(add_months(date(2026, 10, 1), 1)) in card, "карточка оплаты: полоса прогресса и даты")
    ok(len(keyboard_menu()["inline_keyboard"]) == 4, "меню — «как приложение»: кнопки и ссылки на сайт")

    print("9) Целостность разметки сообщений")
    samples = [payment_card({"paid_on": "2026-10-01", "term_months": "3"}),
               payment_card({"paid_on": "2026-09-01", "term_months": "1"}),
               result_card({"fullName": "Иванов <Иван> & Co", "examName": "Тест & Ко", "mode": "general",
                            "percentage": 87, "correctCount": 13, "total": 15, "finishedAt": "2026-10-13T10:00:00Z"}),
               stats_card({"exams": [1, 2], "questionCount": 734}, portal.data),
               results_card(portal.data), alerts_card({}), help_card({})]
    bad = []
    for sample in samples:
        for tag in ("b", "code", "i"):
            if sample.count(f"<{tag}>") != sample.count(f"</{tag}>"):
                bad.append(f"<{tag}>: {sample[:60]}")
    ok(not bad, "во всех карточках теги закрыты" + (f" (проблемы: {bad})" if bad else ""))

    print()
    if errors:
        print(f"ИТОГ: провалено {len(errors)}: ")
        for error in errors:
            print(" ✗", error)
        return 1
    print("ИТОГ: все проверки логики пройдены")
    return 0
