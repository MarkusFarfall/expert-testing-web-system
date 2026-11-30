"""Клиент API портала и заглушка для самопроверки."""

import json
import urllib.error
import urllib.request


class PortalError(Exception):
    pass


class Portal:
    """Клиент собственного API. Только последовательные запросы."""

    def __init__(self, base, password, log):
        self.base = base.rstrip("/")
        self.password = password
        self.log = log
        self.token = ""

    def _request(self, method, path, body=None, timeout=20):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.base + path, data=data, method=method)
        if body is not None:
            request.add_header("content-type", "application/json")
        if self.token:
            request.add_header("x-admin-token", self.token)
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode() or "null")

    def login(self):
        self.token = ""
        payload = self._request("POST", "/admin/login", {"password": self.password})
        self.token = payload["token"]
        return self.token

    def _admin(self, method, path, body=None):
        if not self.token:
            self.login()
        try:
            return self._request(method, path, body)
        except urllib.error.HTTPError as error:
            if error.code in (401, 403):
                self.login()
                return self._request(method, path, body)
            raise

    def overview(self, timeout=15):
        return self._request("GET", "/overview", timeout=timeout)

    def results(self):
        return self._admin("GET", "/admin/stats")


class FakePortal:
    def __init__(self):
        self.ok = True
        self.data = []

    def overview(self, timeout=15):
        if not self.ok:
            raise PortalError("недоступен")
        return {"questionCount": 500, "blockCount": 12, "completedCount": 12, "exams": []}

    def results(self):
        return list(self.data)
