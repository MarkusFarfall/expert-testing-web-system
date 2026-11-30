"""Тонкий клиент Telegram Bot API."""

import json
import os
import re
import time
import urllib.error
import urllib.request


class Tg:
    def __init__(self, token, log):
        self.base = f"https://api.telegram.org/bot{token}"
        self.log = log

    def call(self, method, payload=None, timeout=35):
        body = json.dumps(payload or {}).encode()
        request = urllib.request.Request(f"{self.base}/{method}", data=body,
                                         headers={"content-type": "application/json"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode() or "{}")

    def send(self, action):
        payload = {"chat_id": action["chat_id"], "text": action["text"],
                   "parse_mode": "HTML", "disable_web_page_preview": True}
        if action.get("keyboard"):
            payload["reply_markup"] = action["keyboard"]
        try:
            self.call("sendMessage", payload)
        except urllib.error.HTTPError as error:
            detail = error.read().decode(errors="replace")
            if "parse" not in detail.lower():
                raise
            self.log.warning("разметка не принята, отправляю простым текстом: %s", detail[:120])
            payload["text"] = re.sub(r"<[^>]+>", "", action["text"])
            payload.pop("parse_mode", None)
            self.call("sendMessage", payload)

    def edit(self, action):
        payload = {"chat_id": action["chat_id"], "message_id": action["message_id"],
                   "text": action["text"], "parse_mode": "HTML", "disable_web_page_preview": True}
        payload["reply_markup"] = action.get("keyboard") or {"inline_keyboard": []}
        try:
            self.call("editMessageText", payload)
        except urllib.error.HTTPError as error:
            detail = error.read().decode(errors="replace")
            if "message is not modified" in detail:
                return
            self.log.info("правка сообщения не удалась, отправляю новое: %s", detail[:120])
            self.send({**action, "type": "send"})

    def execute(self, actions):
        for action in actions:
            try:
                if action["type"] == "send":
                    self.send(action)
                elif action["type"] == "edit":
                    self.edit(action)
                elif action["type"] == "ack":
                    self.call("answerCallbackQuery", {"callback_query_id": action["id"]})
            except Exception as error:                      # noqa: BLE001
                self.log.warning("отправка не удалась (%s): %s", action.get("type"), error)

    def setup_profile(self, avatar_path=""):
        """Оформление «как приложение»: имя, аватарка, команды и описания."""
        try:
            self.call("setMyName", {"name": "Экспертиза КТПП — пульт"})
        except Exception as error:                          # noqa: BLE001
            self.log.info("имя бота не изменилось: %s", error)
        if avatar_path and os.path.exists(avatar_path):
            try:
                self._set_avatar(avatar_path)
                self.log.info("аватарка бота обновлена: %s", avatar_path)
            except Exception as error:                      # noqa: BLE001
                self.log.info("аватарку обновить не удалось: %s", error)
        self.call("setMyCommands", {"commands": [
            {"command": "menu", "description": "Главное меню"},
            {"command": "pay", "description": "Оплата ВДС и напоминания"},
            {"command": "stats", "description": "Статистика платформы"},
            {"command": "results", "description": "Последние результаты"},
            {"command": "access", "description": "Доступ к боту (владельцу)"},
            {"command": "help", "description": "Как пользоваться"},
        ]})
        self.call("setMyDescription", {"description":
            "Пульт платформы «Экспертиза КТПП»: результаты тестов, контроль сервера и напоминания об оплате ВДС."})
        self.call("setMyShortDescription", {"short_description":
            "Результаты тестов, контроль сервера и напоминания об оплате ВДС."})

    def _set_avatar(self, path):
        """Аватарка бота ставится через multipart: JSON-описание + файл (attach://)."""
        boundary = "----ktppbot" + str(int(time.time()))
        with open(path, "rb") as handle:
            photo = handle.read()
        parts = []
        parts.append(f"--{boundary}\r\ncontent-disposition: form-data; name=\"photo\"\r\n\r\n"
                     '{"type":"static","photo":"attach://avatar"}\r\n'.encode())
        parts.append(f"--{boundary}\r\ncontent-disposition: form-data; name=\"avatar\"; filename=\"avatar.jpg\"\r\n"
                     "content-type: image/jpeg\r\n\r\n".encode() + photo + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        body = b"".join(parts)
        request = urllib.request.Request(f"{self.base}/setMyProfilePhoto", data=body,
                                         headers={"content-type": f"multipart/form-data; boundary={boundary}"})
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = json.loads(response.read().decode() or "{}")
        if not payload.get("ok"):
            raise RuntimeError(payload.get("description", "не принято"))
