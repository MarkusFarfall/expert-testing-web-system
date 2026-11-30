"""Внешний вид: клавиатуры и карточки сообщений."""

import html
from datetime import datetime

from .config import REMIND_HOUR, SITE, TZ
from .timeutil import add_months, fmt, human_ago, human_left, months_word, parse_iso, today


def btn(text, data):
    return {"text": text, "callback_data": data}


def button_url(text, url):
    return {"text": text, "url": url}


def kb(*rows):
    return {"inline_keyboard": [list(row) for row in rows]}


def keyboard_menu(owner=False):
    rows = [[btn("📊 Статистика", "m:stats"), btn("📝 Результаты", "m:results")],
            [btn("💳 Оплата ВДС", "m:pay")]]
    if owner:
        rows[1].append(btn("🔔 Уведомления", "m:alerts"))
    if owner:
        rows.append([btn("👥 Доступ к боту", "m:access")])
    rows.append([button_url("🌐 Открыть сайт", SITE + "/"), button_url("🛠 Админка", SITE + "/admin/")])
    rows.append([btn("❓ Помощь", "m:help")])
    return kb(*rows)


def keyboard_pay(st):
    reminders_on = st.get("reminders_on", "1") == "1"
    return kb([btn("✅ Я оплатил сегодня", "pay:paid")],
              [btn("📅 Дата последней оплаты", "pay:date"), btn("⏳ Оплаченный срок", "pay:term")],
              [btn(f"🔔 Напоминания: {'включены' if reminders_on else 'выключены'}", "pay:toggle")],
              [btn("⬅️ В меню", "m:menu")])


def keyboard_alerts(st):
    def mark(key):
        return "🟢" if st.get(key, "1") == "1" else "⚪️"
    return kb([btn(f"{mark('alerts_results')} Новые результаты", "al:results")],
              [btn(f"{mark('alerts_server')} Контроль сервера", "al:server")],
              [btn(f"{mark('alerts_digest')} Итоги дня", "al:digest")],
              [btn("⬅️ В меню", "m:menu")])


def keyboard_access(bot):
    rows = []
    for row in bot.access():
        name = self_name = row.get("username") or row.get("id")
        bell = "🔔" if row.get("notify", True) else "🔕"
        rows.append([btn(f"{bell} @{name}", f"ac:bell:{row.get('id') or name}"), btn("✖️", f"ac:del:{row.get('id') or name}")])
    for chat_id, value in bot.requests().items():
        who = f"@{value.get('username')}" if value.get("username") else (value.get("name") or "без имени")
        rows.append([btn(f"✅ {who}", f"ap:allow:{chat_id}"), btn("⛔️", f"ap:deny:{chat_id}")])
    rows.append([btn("⬅️ В меню", "m:menu")])
    return kb(*rows)


def keyboard_back(target="m:menu", text="⬅️ Назад"):
    return kb([btn(text, target)])


def bar(fraction, width=12):
    fraction = max(0.0, min(1.0, fraction))
    filled = int(round(fraction * width))
    return "█" * filled + "░" * (width - filled)


def payment_state(st, on=None):
    on = on or today()
    paid = parse_iso(st.get("paid_on"))
    months = int(st.get("term_months") or 1)
    due = add_months(paid, months) if paid else None
    left = (due - on).days if due else None
    total = ((due - paid).days if paid and due else 1) or 1
    return paid, months, due, left, total


def payment_card(st, title="💳 Оплата ВДС"):
    paid, months, due, left, total = payment_state(st)
    lines = [f"<b>{title}</b>", ""]
    if not paid:
        lines += ["Пока не отмечено, когда вы платили в последний раз.",
                  "Нажмите «📅 Дата последней оплаты» — и я начну считать и напоминать."]
    else:
        done = (paid and due and max(0, min(total, total - max(left, 0)))) or 0
        lines += [
            f"💠 Последняя оплата: <b>{fmt(paid)}</b> ({human_ago(paid)})",
            f"⏳ Оплаченный срок: <b>{months} {months_word(months)}</b>",
            f"📅 Следующий платёж: <b>{fmt(due)}</b>",
        ]
        if left >= 0:
            lines.append(f"⏰ Осталось: <b>{human_left(left)}</b>")
            lines.append(f"<code>{bar(done / total)}</code> {round(done / total * 100)}%")
        else:
            lines.append(f"❗️ <b>Платёж просрочен: {human_left(left)}</b>")
            lines.append(f"<code>{bar(1.0)}</code> 100%")
        lines.append("")
        reminders_on = st.get("reminders_on", "1") == "1"
        lines.append(f"🔔 Напоминания: {'включены' if reminders_on else 'выключены'}"
                     f" (за 7, 3 и 1 день и в день оплаты, в {REMIND_HOUR}:00)")
        if reminders_on and left is not None and left <= 7:
            lines.append(f"⏳ Ближайшее напоминание: {human_left(left)}" if left >= 0 else "⏳ Напоминаю о просрочке каждые 3 дня")
    return "\n".join(lines)


def keyboard_dates():
    return kb([btn("Сегодня", "pay:set:today"), btn("Вчера", "pay:set:yesterday")],
              [btn("1-е число этого месяца", "pay:set:first")],
              [btn("✍️ Ввести дату", "pay:dateinput")],
              [btn("⬅️ Назад", "m:pay")])


def keyboard_terms():
    return kb([btn("1 месяц", "pay:term:1"), btn("3 месяца", "pay:term:3")],
              [btn("6 месяцев", "pay:term:6"), btn("12 месяцев", "pay:term:12")],
              [btn("✍️ Свой срок", "pay:terminput")],
              [btn("⬅️ Назад", "m:pay")])


def escape(value):
    return html.escape(str(value or ""))


def mode_name(mode):
    return {"general": "Общий", "selective": "Выборочный"}.get(mode, "режим")


def result_card(row, heading="✅ <b>Тест завершён</b>"):
    percentage = int(row.get("percentage") or 0)
    mark = "🟢" if percentage >= 80 else "🟡" if percentage >= 60 else "🔴"
    when = row.get("finishedAt") or row.get("startedAt") or ""
    try:
        when = datetime.fromisoformat(when.replace("Z", "+00:00")).astimezone(TZ).strftime("%d.%m.%Y %H:%M")
    except ValueError:
        pass
    exam = row.get("examName") or "Тест"
    return (f"{heading}\n\n🔹 <b>{escape(row.get('fullName'))}</b>\n"
            f"📚 {escape(exam)} · {mode_name(row.get('mode'))} режим\n"
            f"{mark} <b>{percentage}%</b> — {row.get('correctCount')} из {row.get('total')}\n"
            f"🕒 {when}")


def result_keyboard():
    return kb([btn("📊 Статистика", "m:stats"), btn("📝 Все результаты", "m:results")],
              [btn("🏠 В меню", "m:menu")])


def result_local_day(row):
    try:
        return datetime.fromisoformat(row.get("finishedAt", "").replace("Z", "+00:00")).astimezone(TZ).date().isoformat()
    except (ValueError, TypeError):
        return ""


def stats_card(overview, results):
    attempts = [r for r in results if r.get("finishedAt")]
    today_attempts = [r for r in attempts if result_local_day(r) == today().isoformat()]
    percentages = [int(r.get("percentage") or 0) for r in attempts]
    average = round(sum(percentages) / len(percentages)) if percentages else 0
    best = max(attempts, key=lambda r: r.get("percentage") or 0, default=None)
    lines = ["📊 <b>Статистика платформы</b>", ""]
    lines.append(f"📚 Тесты: <b>{len(overview.get('exams') or [])}</b>, вопросов: <b>{overview.get('questionCount', 0)}</b>")
    lines.append(f"🧠 Пройдено тестов: <b>{len(attempts)}</b>")
    lines.append(f"📅 Сегодня: <b>{len(today_attempts)}</b>")
    if attempts:
        lines.append(f"🎯 Средний результат: <b>{average}%</b>")
        lines.append(f"<code>{bar(average / 100)}</code>")
        if best:
            lines.append(f"🏆 Лучший: <b>{int(best.get('percentage') or 0)}%</b> — {escape(best.get('fullName'))}")
    else:
        lines.append("Пока ни одного завершённого теста.")
    return "\n".join(lines)


def results_card(results):
    attempts = sorted([r for r in results if r.get("finishedAt")], key=lambda r: r.get("finishedAt") or "", reverse=True)[:6]
    if not attempts:
        return "📝 <b>Последние результаты</b>\n\nЗавершённых тестов пока нет."
    lines = ["📝 <b>Последние результаты</b>", ""]
    for row in attempts:
        stamp = row.get("finishedAt") or ""
        try:
            stamp = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(TZ).strftime("%d.%m %H:%M")
        except ValueError:
            pass
        lines.append(f"• {stamp} — {escape(row.get('fullName'))} — <b>{int(row.get('percentage') or 0)}%</b>"
                     f" ({escape(row.get('examName') or 'Тест')})")
    return "\n".join(lines)


def alerts_card(st):
    return ("🔔 <b>Уведомления</b>\n\n"
            "Здесь видно, о чём бот пишет сам:\n"
            "🟢 новые результаты тестов,\n"
            "🟢 контроль сервера (API не отвечает / поднялся / перезапуск),\n"
            "🟢 итоги дня в 21:00.\n\n"
            "Нажмите на строку, чтобы включить или выключить.")


def help_card(st):
    return ("❓ <b>Как пользоваться</b>\n\n"
            "📊 <b>Статистика</b> — вопросы, тесты, результаты.\n"
            "📝 <b>Результаты</b> — последние завершённые тесты.\n"
            "💳 <b>Оплата ВДС</b> — отметить дату оплаты и срок; бот сам напомнит за 7, 3 и 1 день, "
            "в день оплаты и при просрочке (в 10:00).\n"
            "🔔 <b>Уведомления</b> — что присылать, а что нет.\n\n"
            "Команды: /menu — меню, /pay — оплата, /stats — статистика, /results — результаты, /id — мой ID.\n\n"
            "💡 Данные живут на вашем сервере (ВДС) — это личный пульт, посторонние в него не попадут.")
