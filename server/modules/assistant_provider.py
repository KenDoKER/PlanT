"""OpenAI-compatible Chat Completions over verified public HTTPS."""

import http.client
import ipaddress
import json
import re
import socket
import ssl
from urllib.parse import urlsplit, urlunsplit

from plant_core.http import Problem

MAX_RESPONSE = 256 * 1024


def normalize_endpoint(value: str) -> str:
    try:
        url = urlsplit(value)
        hostname = (url.hostname or "").encode("idna").decode("ascii")
        if (
            url.scheme != "https" or not hostname
            or url.username is not None or url.password is not None
            or url.port not in (443, None) or url.query or url.fragment
            or not re.fullmatch(r"[a-z0-9.-]+", hostname)
            or not re.fullmatch(r"(?:/[a-zA-Z0-9_.~-]+)*/?", url.path)
            or any(part in (".", "..") for part in url.path.split("/"))
        ):
            raise ValueError
    except (ValueError, UnicodeError):
        raise Problem(422, "Укажите публичный HTTPS-адрес API без параметров и логина") from None
    return urlunsplit(("https", hostname, url.path.rstrip("/"), "", ""))


def public_address(hostname: str) -> str:
    try:
        records = socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)
    except OSError:
        raise Problem(502, "Не удалось найти сервер провайдера") from None
    addresses = [ipaddress.ip_address(record[4][0]) for record in records]
    if not addresses or any(
        not address.is_global or address.is_multicast or address.is_reserved
        or getattr(address, "ipv4_mapped", None) is not None
        for address in addresses
    ):
        raise Problem(422, "API провайдера должен быть доступен по публичному адресу")
    return str(next((address for address in addresses if address.version == 4), addresses[0]))


class ProviderConnection(http.client.HTTPSConnection):
    def __init__(self, hostname: str, address: str):
        super().__init__(hostname, 443, timeout=12)
        self.address = address

    def connect(self):
        # Connect to the checked address while retaining TLS verification of the original host.
        sock = socket.create_connection((self.address, self.port), self.timeout)
        try:
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except Exception:
            sock.close()
            raise


def complete(endpoint: str, api_key: str, model: str, messages: list, tools: list, **options) -> dict:
    url = urlsplit(normalize_endpoint(endpoint))
    connection = ProviderConnection(url.hostname, public_address(url.hostname))
    path = url.path if url.path.endswith("/chat/completions") else url.path + "/chat/completions"
    try:
        connection.request(
            "POST", path,
            body=json.dumps({"model": model, "messages": messages, "tools": tools, **options}),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        )
        response = connection.getresponse()
        if response.status in (401, 403):
            raise Problem(422, "Провайдер отклонил API-ключ или доступ к модели")
        if response.status == 429:
            raise Problem(429, "Провайдер достиг своего лимита запросов")
        if response.status >= 300:
            raise Problem(502, "Проверьте адрес API, имя модели и поддержку вызова инструментов")
        raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise ValueError
        message = json.loads(raw)["choices"][0]["message"]
        if not isinstance(message, dict):
            raise ValueError
        return message
    except (OSError, http.client.HTTPException, ValueError, TypeError, KeyError, IndexError):
        raise Problem(502, "Провайдер недоступен или вернул неподдерживаемый ответ") from None
    finally:
        connection.close()
