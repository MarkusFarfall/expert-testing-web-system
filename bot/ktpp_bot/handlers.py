"""Логика бота: команды, кнопки, доступы, напоминания, уведомления."""

import hmac
import html
import os
import re
import time
from datetime import timedelta

from .config import DIGEST_HOUR, HEALTH_EVERY, REMIND_DAYS, REMIND_HOUR, RESULTS_EVERY
from .timeutil import days_word, fmt, months_word, now_local, parse_user_date, today
from .ui import alerts_card, btn, escape, help_card, kb, keyboard_access, keyboard_alerts, keyboard_back, keyboard_dates, keyboard_menu, keyboard_pay, keyboard_terms, payment_card, payment_state, result_card, result_keyboard, result_local_day, results_card, stats_card


class Bot:
    def __init__(self, cfg, store, portal, log):
        self.cfg = cfg
        self.store = store
        self.portal = portal
        self.log = log
        self.state = {}
        self.last_health = 0
        self.last_results = 0

    # — помощники —
    def settings(self):
        return self.store.as_dict()

    def owner_chat(self):
        return self.store.get("owner_chat") or self.cfg.owner

    def is_owner(self, chat_id):
        return str(chat_id) == str(self.owner_chat())

    # — доступ по @юзернейму —
    def access(self):
        return self.store.get_json("access", [])

    def save_access(self, rows):
        self.store.set_json("access", rows)

    @staticmethod
    def norm_username(raw):
        return (raw or "").strip().lstrip("@").lower()

    def find_access(self, username="", chat_id=None):
        username = self.norm_username(username)
        for row in self.access():
            if (username and self.norm_username(row.get("username")) == username) or (chat_id and str(row.get("id")) == str(chat_id)):
                return row
        return None

    def is_allowed(self, chat_id, username=""):
        if self.is_owner(chat_id):
            return True
        # A username is an invitation, never a replacement for a bound Telegram ID.
        row = self.find_access(chat_id=chat_id)
        return row is not None

    def notify_ids(self):
        """Кому приходят уведомления: владелец и те, у кого включены уведомления."""
        ids = []
        owner = self.owner_chat()
        if owner:
            ids.append(str(owner))
        for row in self.access():
            if row.get("id") and row.get("notify", True) and str(row.get("id")) not in ids:
                ids.append(str(row.get("id")))
        return ids

    def add_access(self, username, chat_id=None, note="", notify=True):
        username = self.norm_username(username)
        rows = self.access()
        row = None
        for item in rows:                                  # ищем в том же списке, который сохраним
            same_name = username and self.norm_username(item.get("username")) == username
            same_id = chat_id and str(item.get("id")) == str(chat_id)
            if same_name or same_id:
                row = item
                break
        if row is not None:
            if chat_id:
                row["id"] = str(chat_id)
            if username:
                row["username"] = username
            row["notify"] = notify
            if note:
                row["note"] = note
        else:
            rows.append({"username": username, "id": str(chat_id) if chat_id else "", "note": note,
                         "notify": notify, "added": now_local().strftime("%d.%m.%Y %H:%M")})
        self.save_access(rows)

    def remove_access(self, username="", chat_id=None):
        rows = [r for r in self.access()
                if not ((username and self.norm_username(r.get("username")) == self.norm_username(username))
                        or (chat_id and str(r.get("id")) == str(chat_id)))]
        self.save_access(rows)

    def requests(self):
        return self.store.get_json("requests", {})

    def save_requests(self, value):
        self.store.set_json("requests", value)

    def owner_send(self, text, keyboard=None):
        """Уведомление всем, кому оно адресовано."""
        return [self.send(text, keyboard, chat) for chat in self.notify_ids()]

    def send(self, text, keyboard=None, chat_id=None):
        return {"type": "send", "chat_id": chat_id or self.owner_chat(), "text": text, "keyboard": keyboard}

    def keyboard_for(self, chat_id):
        return keyboard_menu(self.is_owner(chat_id))

    def edit(self, chat_id, message_id, text, keyboard=None):
        return {"type": "edit", "chat_id": chat_id, "message_id": message_id, "text": text, "keyboard": keyboard}

    # — входящие сообщения —
    def on_update(self, update):
        if "callback_query" in update:
            return self.on_callback(update["callback_query"])
        if "message" in update:
            return self.on_message(update["message"])
        return []

    def on_message(self, message):
        chat_id = (message.get("chat") or {}).get("id")
        text = (message.get("text") or "").strip()
        text = re.sub(r"^(/\w+)@\w+", r"\1", text)
        if not chat_id:
            return []
        sender = message.get("from") or {}
        username = sender.get("username") or ""
        # Bind an unused invitation once. Reassigned usernames cannot steal access.
        if message.get("chat", {}).get("type", "private") != "private":
            return [self.send("Откройте личный чат с ботом — в группах пульт недоступен.", None, chat_id)]
        if sender.get("id") is not None and str(sender["id"]) != str(chat_id):
            return []
        if username:
            row = self.find_access(username=username)
            if row and not row.get("id"):
                self.add_access(username, chat_id, row.get("note", ""), bool(row.get("notify", True)))
        # Bootstrap/recovery requires a configured secret. Existing owner IDs are preserved.
        code = text.split(maxsplit=1)[1].strip() if text.startswith("/start ") else ""
        recovery = bool(self.cfg.owner_code and code and hmac.compare_digest(code.encode(), self.cfg.owner_code.encode()))
        if recovery or (not self.owner_chat() and text.startswith("/start")):
            if recovery:
                self.store.set("owner_chat", str(chat_id))
                self.log.info("назначен владелец бота: %s (@%s)", chat_id, username or "—")
                return [self.send("👋 <b>Вы владелец пульта.</b>\n\nТеперь сюда приходят результаты тестов, "
                                  "предупреждения о сервере и напоминания об оплате ВДС.", self.keyboard_for(chat_id), chat_id=chat_id)]
            return [self.send("🔒 Вход владельца закрыт. Укажите OWNER_CHAT или OWNER_CODE в настройках сервера.", None, chat_id)]
        if not self.is_allowed(chat_id, username):
            if text.startswith("/start"):
                pending = self.requests()
                if str(chat_id) in pending:
                    return [self.send("⏳ Заявка уже отправлена — владелец увидит её и откроет доступ.", None, chat_id)]
                pending[str(chat_id)] = {"username": username, "name": sender.get("first_name", ""),
                                         "at": now_local().strftime("%d.%m %H:%M")}
                self.save_requests(pending)
                who = escape(f"@{username}" if username else (sender.get("first_name") or "без имени"))
                notice = [self.send(f"🔔 <b>Заявка на доступ</b>\n\n{who} (id <code>{chat_id}</code>) просит доступ к пульту.",
                                    kb([btn("✅ Разрешить", f"ap:allow:{chat_id}"), btn("⛔️ Отклонить", f"ap:deny:{chat_id}")]),
                                    self.owner_chat())] if self.owner_chat() else []
                return notice + [self.send("Заявка отправлена владельцу ⏳ Доступ откроют — и я сразу напишу.", None, chat_id)]
            return [self.send("🔒 Доступа нет. Напишите /start — отправлю заявку владельцу.", None, chat_id)]
        if text.startswith("/id"):
            return [self.send(f"🆔 Ваш chat id: <code>{chat_id}</code>\n👤 Юзернейм: @{escape(username) if username else '— нет —'}", self.keyboard_for(chat_id), chat_id=chat_id)]
        if text.startswith("/access") or text.startswith("/allow") or text.startswith("/deny"):
            return self.access_command(chat_id, text, sender)
        if text.startswith("/start"):
            self.store.set(f"pending:{chat_id}", "")
            name = html.escape((message.get("from") or {}).get("first_name") or "")
            return [self.send(f"👋 <b>Здравствуйте{', ' + name if name else ''}!</b>\n\n"
                              "Это пульт платформы «Экспертиза КТПП».\n"
                              "Я присылаю результаты тестов, слежу за сервером и напоминаю про оплату ВДС.",
                              keyboard_menu(self.is_owner(chat_id)), chat_id=chat_id)]
        if text.startswith(("/menu", "/help")):
            self.store.set(f"pending:{chat_id}", "")
            return [self.send(help_card(self.settings()) if text.startswith("/help") else "🏠 <b>Главное меню</b>", self.keyboard_for(chat_id), chat_id=chat_id)]
        if text.startswith("/pay"):
            return [self.edit_or_send(chat_id, None, payment_card(self.settings()), (keyboard_pay(self.settings()) if self.is_owner(chat_id) else keyboard_menu(False)))]
        if text.startswith("/stats"):
            return [self.stats_action(chat_id)]
        if text.startswith("/results"):
            return [self.results_action(chat_id)]
        if text.startswith("/cancel"):
            self.store.set(f"pending:{chat_id}", "")
            return [self.send("Отменено.", self.keyboard_for(chat_id), chat_id=chat_id)]
        pending = self.store.get(f"pending:{chat_id}", "")
        if pending:
            return self.on_pending(pending, text, chat_id)
        return [self.send("Выберите, что нужно 👇", self.keyboard_for(chat_id), chat_id=chat_id)]

    def edit_or_send(self, chat_id, message_id, text, keyboard):
        if message_id:
            return self.edit(chat_id, message_id, text, keyboard)
        return self.send(text, keyboard, chat_id)

    def on_pending(self, pending, text, chat_id):
        if not self.is_owner(chat_id):
            return [self.send("🔒 Изменять настройки может только владелец.", None, chat_id)]
        if pending == "date":
            parsed = parse_user_date(text)
            if not parsed:
                return [self.send("Не разобрал дату 🤔 Напишите в виде <b>ДД.ММ.ГГГГ</b>, например 01.10.2026.", keyboard_back("m:pay"), chat_id=chat_id)]
            if parsed > today():
                return [self.send("Дата в будущем — так не бывает 🙂 Напишите дату последней оплаты.", keyboard_back("m:pay"), chat_id=chat_id)]
            self.store.set(f"pending:{chat_id}", "")
            self.store.set("paid_on", parsed.isoformat())
            return [self.send("Записал ✅\n\n" + payment_card(self.settings()), (keyboard_pay(self.settings()) if self.is_owner(chat_id) else keyboard_menu(False)), chat_id=chat_id)]
        if pending == "term":
            digits = re.findall(r"\d+", text)
            months = int(digits[0]) if digits else 0
            if not 1 <= months <= 60:
                return [self.send("Напишите срок числом месяцев — от 1 до 60 (например: 3).", keyboard_back("m:pay"), chat_id=chat_id)]
            self.store.set(f"pending:{chat_id}", "")
            self.store.set("term_months", months)
            return [self.send("Записал ✅\n\n" + payment_card(self.settings()), (keyboard_pay(self.settings()) if self.is_owner(chat_id) else keyboard_menu(False)), chat_id=chat_id)]
        return []

    # — нажатия кнопок —
    def on_callback(self, query):
        chat_id = ((query.get("message") or {}).get("chat") or {}).get("id")
        message_id = (query.get("message") or {}).get("message_id")
        data = query.get("data") or ""
        if not chat_id:
            return []
        ack = {"type": "ack", "id": query.get("id")}
        sender = query.get("from") or {}
        private = ((query.get("message") or {}).get("chat") or {}).get("type", "private") == "private"
        if not private or (sender.get("id") is not None and str(sender["id"]) != str(chat_id)):
            return [ack]
        if not self.is_allowed(chat_id):
            return [ack, self.send("🔒 Доступа нет.", None, chat_id)]
        read_only = {"m:menu", "m:stats", "m:results", "m:pay", "m:help", "cancel"}
        if not self.is_owner(chat_id) and data not in read_only:
            return [ack, self.send("🔒 Изменять настройки и доступ может только владелец.", None, chat_id)]
        state = self.settings()
        actions = [ack]
        if data == "m:menu":
            self.store.set(f"pending:{chat_id}", "")
            actions.append(self.edit_or_send(chat_id, message_id, "🏠 <b>Главное меню</b>", self.keyboard_for(chat_id)))
        elif data == "m:pay":
            self.store.set(f"pending:{chat_id}", "")
            actions.append(self.edit_or_send(chat_id, message_id, payment_card(state), keyboard_pay(state) if self.is_owner(chat_id) else keyboard_menu(False)))
        elif data == "m:alerts":
            actions.append(self.edit_or_send(chat_id, message_id, alerts_card(state), keyboard_alerts(state)))
        elif data == "m:help":
            actions.append(self.edit_or_send(chat_id, message_id, help_card(state), keyboard_menu(self.is_owner(chat_id))))
        elif data == "m:access":
            actions.append(self.edit_or_send(chat_id, message_id, self.access_card(), keyboard_access(self)))
        elif data.startswith("ap:allow:"):
            target = data.split(":")[2]
            pending = self.requests()
            value = pending.pop(target, None)
            if value is None:
                return [ack, self.send("Заявка уже обработана. Обновите список доступа.", keyboard_access(self), chat_id)]
            self.save_requests(pending)
            self.add_access(value.get("username", ""), target, "", True)
            who = escape(f"@{value.get('username')}" if value.get("username") else (value.get("name") or target))
            actions.append(self.edit_or_send(chat_id, message_id, f"✅ Доступ открыт: {who}.", keyboard_access(self)))
            actions.append(self.send("✅ Доступ открыт. Добро пожаловать в пульт КТПП!", keyboard_menu(False), target))
        elif data.startswith("ap:deny:"):
            target = data.split(":")[2]
            pending = self.requests()
            pending.pop(target, None)
            self.save_requests(pending)
            actions.append(self.edit_or_send(chat_id, message_id, "⛔️ Заявка отклонена.", keyboard_access(self)))
            actions.append(self.send("⛔️ Владелец отклонил заявку на доступ.", None, target))
        elif data.startswith("ac:bell:"):
            key = data.split(":", 2)[2]
            rows = self.access()
            for item in rows:
                same_name = not key.isdigit() and self.norm_username(item.get("username")) == self.norm_username(key)
                same_id = key.isdigit() and str(item.get("id")) == key
                if same_name or same_id:
                    item["notify"] = not item.get("notify", True)
                    break
            self.save_access(rows)
            actions.append(self.edit_or_send(chat_id, message_id, self.access_card(), keyboard_access(self)))
        elif data.startswith("ac:del:"):
            key = data.split(":", 2)[2]
            self.remove_access(username=key if not key.isdigit() else "", chat_id=key if key.isdigit() else None)
            actions.append(self.edit_or_send(chat_id, message_id, "✖️ Доступ закрыт.\n\n" + self.access_card(), keyboard_access(self)))
        elif data == "m:stats":
            actions.append(self.stats_action(chat_id))
        elif data == "m:results":
            actions.append(self.results_action(chat_id))
        elif data == "pay:paid":
            self.store.set("paid_on", today().isoformat())
            fresh = self.settings()
            actions.append(self.edit_or_send(chat_id, message_id,
                           "Принято ✅ Сегодняшняя дата записана как последняя оплата.\n\n" + payment_card(fresh), keyboard_pay(fresh)))
        elif data == "pay:date":
            actions.append(self.edit_or_send(chat_id, message_id, "📅 <b>Когда вы платили в последний раз?</b>", keyboard_dates()))
        elif data.startswith("pay:set:"):
            kind = data.split(":")[2]
            value = today() if kind == "today" else (today() - timedelta(days=1)) if kind == "yesterday" else today().replace(day=1)
            self.store.set("paid_on", value.isoformat())
            fresh = self.settings()
            actions.append(self.edit_or_send(chat_id, message_id, "Записал ✅\n\n" + payment_card(fresh), keyboard_pay(fresh)))
        elif data == "pay:dateinput":
            self.store.set(f"pending:{chat_id}", "date")
            actions.append(self.edit_or_send(chat_id, message_id,
                           "✍️ Напишите дату последней оплаты — например <b>01.10.2026</b> (или 01.10).", keyboard_back("m:pay")))
        elif data == "pay:term":
            actions.append(self.edit_or_send(chat_id, message_id, "⏳ <b>На какой срок оплачен ВДС?</b>", keyboard_terms()))
        elif data.startswith("pay:term:"):
            months = int(data.split(":")[2])
            self.store.set("term_months", months)
            fresh = self.settings()
            actions.append(self.edit_or_send(chat_id, message_id, "Записал ✅\n\n" + payment_card(fresh), keyboard_pay(fresh)))
        elif data == "pay:terminput":
            self.store.set(f"pending:{chat_id}", "term")
            actions.append(self.edit_or_send(chat_id, message_id,
                           "✍️ Напишите срок в месяцах — например <b>2</b>.", keyboard_back("m:pay")))
        elif data == "pay:toggle":
            fresh_on = "0" if state.get("reminders_on", "1") == "1" else "1"
            self.store.set("reminders_on", fresh_on)
            fresh = self.settings()
            note = "🔔 Напоминания включены." if fresh_on == "1" else "🔕 Напоминания выключены."
            actions.append(self.edit_or_send(chat_id, message_id, note + "\n\n" + payment_card(fresh), keyboard_pay(fresh)))
        elif data.startswith("al:"):
            key = {"results": "alerts_results", "server": "alerts_server", "digest": "alerts_digest"}.get(data.split(":")[1])
            if key:
                self.store.set(key, "0" if state.get(key, "1") == "1" else "1")
            fresh = self.settings()
            actions.append(self.edit_or_send(chat_id, message_id, alerts_card(fresh), keyboard_alerts(fresh)))
        elif data == "cancel":
            self.store.set(f"pending:{chat_id}", "")
            actions.append(self.edit_or_send(chat_id, message_id, "Отменено.", self.keyboard_for(chat_id)))
        return actions

    # — доступ —
    def access_command(self, chat_id, text, sender):
        if not self.is_owner(chat_id):
            return [self.send("🔒 Управлять доступом может только владелец.", None, chat_id)]
        parts = text.split()
        command = parts[0].split("@")[0]
        if command in ("/allow", "/deny") and len(parts) >= 2:
            target = self.norm_username(parts[1]) if parts[1].startswith("@") or not parts[1].isdigit() else parts[1]
            if not target:
                return [self.send("Напишите, кого добавить: <code>/allow @username</code>", None, chat_id)]
            row = self.find_access(username=target if not str(target).isdigit() else "", chat_id=target if str(target).isdigit() else None)
            if command == "/deny":
                if not row:
                    return [self.send("Такого доступа нет.", None, chat_id)]
                self.remove_access(username=row.get("username"), chat_id=row.get("id"))
                pending = {k: v for k, v in self.requests().items() if str(k) != str(row.get("id"))}
                self.save_requests(pending)
                return [self.send(f"✖️ Доступ @{escape(row.get('username') or row.get('id'))} закрыт.", keyboard_menu(True))]
            note = " ".join(parts[2:])
            notify = "notify" in [p.lower() for p in parts]
            self.add_access("" if str(target).isdigit() else target, target if str(target).isdigit() else None, note, notify)
            pending = self.requests()
            pending.pop(str(chat_id), None)
            self.save_requests(pending)
            return [self.send(f"✅ @{escape(self.norm_username(target))} добавлен{' (с уведомлениями)' if notify else ''}.\n"
                              "Человек получит доступ, когда напишет боту /start — вход по @юзернейму, id запомню автоматически.",
                              keyboard_menu(True))]
        return [self.send(self.access_card(), keyboard_access(self), chat_id)]

    def access_card(self):
        rows = self.access()
        pending = self.requests()
        lines = ["👥 <b>Доступ к боту</b>", ""]
        lines.append(f"👑 Владелец: id <code>{self.owner_chat() or '—'}</code>")
        if rows:
            lines.append("")
            lines.append("<b>Доверенные</b> (вход по @юзернейму):")
            for row in rows:
                mark = "🔔" if row.get("notify", True) else "🔕"
                lines.append(f"• {mark} @{escape(row.get('username') or '—')}"
                             + (f" · id <code>{row.get('id')}</code>" if row.get("id") else " · ждём /start")
                             + (f" · {escape(row.get('note'))}" if row.get("note") else ""))
        else:
            lines += ["", "Доверенных пока нет."]
        if pending:
            lines += ["", f"⏳ <b>Заявки</b>: {len(pending)}"]
            for value in pending.values():
                who = escape(f"@{value.get('username')}" if value.get("username") else value.get("name") or "без имени")
                lines.append(f"• {who} · {escape(value.get('at', ''))}")
        lines += ["", "Добавить: <code>/allow @username</code> (с уведомлениями: <code>/allow @username notify</code>)",
                  "Закрыть доступ: <code>/deny @username</code>"]
        return "\n".join(lines)

    # — разделы —
    def stats_action(self, chat_id=None):
        try:
            overview = self.portal.overview()
        except Exception as error:                       # noqa: BLE001
            self.log.warning("статистика: %s", error)
            return self.send("Не получилось получить статистику — сервер не ответил. Попробуйте позже.", self.keyboard_for(chat_id), chat_id=chat_id)
        try:
            results = self.portal.results()
        except Exception:                                 # noqa: BLE001
            results = []
        return self.send(stats_card(overview, results), self.keyboard_for(chat_id), chat_id=chat_id)

    def results_action(self, chat_id=None):
        try:
            rows = self.portal.results()
        except Exception as error:                        # noqa: BLE001
            self.log.warning("результаты: %s", error)
            return self.send("Не получилось получить результаты — сервер не ответил.", self.keyboard_for(chat_id), chat_id=chat_id)
        return self.send(results_card(rows), self.keyboard_for(chat_id), chat_id=chat_id)

    # — фон: проверки и напоминания —
    def health_step(self):
        if self.store.get("alerts_server", "1") != "1":
            return []
        actions = []
        fails = int(self.store.get("health_fails") or 0)
        try:
            self.portal.overview(timeout=10)
            if self.store.get("health_down") == "1":
                since = self.store.get("health_down_since") or ""
                note = f"\n🕒 Простой с {since}" if since else ""
                actions = [self.send(f"✅ <b>Сервер снова работает</b>{note}", keyboard_menu(), chat)
                           for chat in self.notify_ids()]
            self.store.set("health_down", "0")
            self.store.set("health_fails", 0)
        except Exception as error:                         # noqa: BLE001
            fails += 1
            self.store.set("health_fails", fails)
            if fails >= 2 and self.store.get("health_down") != "1":
                actions = [self.send("⚠️ <b>Сервер не отвечает</b>\n\nПроверка не удалась дважды подряд. "
                                     "Сторож перезапустит API, если сбой не пройдёт сам.", keyboard_menu(), chat)
                           for chat in self.notify_ids()]
                self.store.set("health_down", "1")
                self.store.set("health_down_since", now_local().strftime("%d.%m %H:%M"))
                self.log.warning("API недоступен: %s", error)
        return actions

    def watchdog_step(self):
        if self.store.get("alerts_server", "1") != "1":
            return []
        path = self.cfg.watchdog_log
        if not os.path.exists(path):
            return []
        size = os.path.getsize(path)
        seen = int(self.store.get("watchdog_pos") or 0)
        if size < seen:
            seen = 0
        if size == seen:
            return []
        with open(path, encoding="utf-8", errors="replace") as f:
            f.seek(seen)
            fresh = f.read()
        self.store.set("watchdog_pos", size)
        lines = [line for line in fresh.splitlines() if "перезапущен" in line]
        if not lines:
            return []
        return [self.send("🔧 <b>Сторож перезапустил API</b>\n\nСбой повторился дважды подряд — "
                          "контейнер поднят заново, данные не затронуты.", keyboard_menu(), chat)
                for chat in self.notify_ids()]

    def results_step(self):
        if self.store.get("alerts_results", "1") != "1" or not self.owner_chat():
            return []
        try:
            rows = self.portal.results()
        except Exception:                                  # noqa: BLE001
            return []
        finished = sorted([r for r in rows if r.get("finishedAt")], key=lambda r: r.get("finishedAt") or "")
        if not finished:
            return []
        seen = self.store.get("last_result_at") or ""
        fresh = [r for r in finished if (r.get("finishedAt") or "") > seen]
        self.store.set("last_result_at", max((r.get("finishedAt") or "") for r in finished))
        if not seen:
            return []                                      # первый запуск — просто запоминаем
        return [self.send(result_card(row), result_keyboard(), chat) for row in fresh for chat in self.notify_ids()]

    def payment_step(self, now=None):
        now = now or now_local()
        if not self.owner_chat():
            return []
        state = self.settings()
        paid, months, due, left, total = payment_state(state, on=now.date())
        if not paid or left is None:
            return []
        if state.get("reminders_on", "1") != "1" or now.hour < REMIND_HOUR:
            return []
        fire = left in REMIND_DAYS or (left < 0 and (left == -1 or (-left) % 3 == 0))
        if not fire:
            return []
        key = f"{now.date().isoformat()}:{left}"
        if self.store.get("last_reminder") == key:
            return []
        self.store.set("last_reminder", key)
        if left > 0:
            text = (f"🔔 <b>Напоминание: оплата ВДС через {left} {days_word(left)}</b>\n\n"
                    f"📅 Дата платежа: <b>{fmt(due)}</b>\n"
                    f"💠 Предыдущая оплата: {fmt(paid)} ({months} {months_word(months)})")
        elif left == 0:
            text = (f"🚨 <b>Сегодня день оплаты ВДС</b>\n\n"
                    f"📅 Платёж заканчивается сегодня ({fmt(due)}).\n"
                    "После оплаты нажмите «✅ Я оплатил сегодня» — и я сдвину напоминания.")
        else:
            text = (f"❗️ <b>Оплата ВДС просрочена на {-left} {days_word(-left)}</b>\n\n"
                    f"📅 Платёж ожидался {fmt(due)}.\n"
                    "Оплатите и отметьте кнопкой ниже — напоминания прекратятся.")
        return [self.send(text, kb([btn("✅ Я оплатил сегодня", "pay:paid")], [btn("💳 Настройки оплаты", "m:pay")]), chat)
                for chat in self.notify_ids()]

    def digest_step(self, now=None):
        now = now or now_local()
        if self.store.get("alerts_digest", "1") != "1" or now.hour < DIGEST_HOUR or not self.owner_chat():
            return []
        key = f"digest:{now.date().isoformat()}"
        if self.store.get(key) == "1":
            return []
        try:
            rows = self.portal.results()
        except Exception:                                  # noqa: BLE001
            return []
        day = now.date().isoformat()
        today_rows = [r for r in rows if result_local_day(r) == day]
        if not today_rows:
            return []
        self.store.set(key, "1")
        percentages = [int(r.get("percentage") or 0) for r in today_rows]
        best = max(today_rows, key=lambda r: r.get("percentage") or 0)
        text = (f"🌙 <b>Итоги дня</b>\n\n"
                f"📅 {now.strftime('%d.%m.%Y')}\n"
                f"🧠 Пройдено тестов: <b>{len(today_rows)}</b>\n"
                f"🎯 Средний результат: <b>{round(sum(percentages) / len(percentages))}%</b>\n"
                f"🏆 Лучший: <b>{int(best.get('percentage') or 0)}%</b> — {escape(best.get('fullName'))}")
        return [self.send(text, keyboard_menu(), chat) for chat in self.notify_ids()]

    def scheduler_step(self, now=None):
        now = now or now_local()
        actions = []
        stamp = time.time()
        if stamp - self.last_health >= HEALTH_EVERY:
            self.last_health = stamp
            actions += self.health_step()
            actions += self.watchdog_step()
        if stamp - self.last_results >= RESULTS_EVERY:
            self.last_results = stamp
            actions += self.results_step()
        actions += self.payment_step(now)
        actions += self.digest_step(now)
        return actions
