"""Локальное хранилище состояния бота (SQLite)."""

import json
import os
import sqlite3
import threading


class Store:
    def __init__(self, path):
        if path != ":memory:":
            os.makedirs(os.path.dirname(path), exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        with self.lock:
            self.db.execute("create table if not exists settings(key text primary key, value text)")
            self.db.commit()

    def get(self, key, default=None):
        with self.lock:
            row = self.db.execute("select value from settings where key = ?", (key,)).fetchone()
        return row[0] if row else default

    def set(self, key, value):
        with self.lock:
            self.db.execute("insert into settings(key, value) values(?, ?) on conflict(key) do update set value = excluded.value",
                            (key, "" if value is None else str(value)))
            self.db.commit()

    def as_dict(self):
        with self.lock:
            return dict(self.db.execute("select key, value from settings").fetchall())

    def get_json(self, key, default):
        raw = self.get(key)
        if not raw:
            return default
        try:
            return json.loads(raw)
        except ValueError:
            return default

    def set_json(self, key, value):
        self.set(key, json.dumps(value, ensure_ascii=False))
