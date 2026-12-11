"""MCP-адаптер: Quasar Bridge 0.8.x + ha-mcp 9.x.

Bridge ищет разрешение Assist в exposed_to.conversation на верхнем уровне
документа. ha-mcp отдаёт его в entity_entry.options.conversation.should_expose
(одиночный вызов) либо как {"entity_id": {"conversation": true}} (массовый).
Адаптер добавляет ожидаемые поля, не меняя смысл данных.

Запуск: MCP_UPSTREAM=<url> python3 src/mcp_proxy.py
"""
import json
import os
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ADAPTER_VERSION = "1.2.0"

UPSTREAM = os.environ.get("MCP_UPSTREAM", "")
BIND = os.environ.get("MCP_PROXY_BIND", "0.0.0.0")
PORT = int(os.environ.get("MCP_PROXY_PORT", "8899"))
LISTEN = (BIND, PORT)
LOG_PATH = os.environ.get("MCP_PROXY_LOG", os.path.expanduser("~/mcp-proxy/mcp.log"))
LOG_LIMIT = int(os.environ.get("MCP_PROXY_LOG_LIMIT", str(5 * 1024 * 1024)))
MAX_BODY = int(os.environ.get("MCP_PROXY_MAX_BODY", str(1024 * 1024)))
TIMEOUT = float(os.environ.get("MCP_PROXY_TIMEOUT", "180"))
PASS_HEADERS = (
    "content-type",
    "accept",
    "mcp-session-id",
    "mcp-protocol-version",
    "authorization",
)


def log(text):
    """Пишет строку в журнал, ротируя файл при превышении лимита."""
    try:
        if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > LOG_LIMIT:
            os.replace(LOG_PATH, LOG_PATH + ".1")
        with open(LOG_PATH, "a", encoding="utf-8") as fh:
            fh.write(text + "\n")
    except Exception:
        pass


def to_obj(raw, ctype):
    """Возвращает объект JSON-RPC из ответа сервера (JSON или SSE)."""
    text = raw.decode("utf-8", "replace").strip()
    if "event-stream" in ctype or text.startswith(("event:", "data:")):
        objs = []
        for line in text.splitlines():
            if line.startswith("data:"):
                try:
                    objs.append(json.loads(line[5:].strip()))
                except Exception:
                    pass
        for item in objs:
            if isinstance(item, dict) and ("result" in item or "error" in item):
                return item
        return objs[-1] if objs else None
    return json.loads(text) if text else None


def patch_inner(inner):
    """Добавляет exposed_to туда, где его ждёт Bridge. True, если что-то изменили."""
    if not isinstance(inner, dict):
        return False
    changed = False

    exposed = inner.get("exposed_entities")
    if isinstance(exposed, dict):
        for key, value in list(exposed.items()):
            if not isinstance(value, dict):
                continue
            if "exposed_to" in value or "entity_entry" in value:
                continue
            exposed[key] = {"exposed_to": {"conversation": bool(value.get("conversation"))}}
            changed = True

    entry = inner.get("entity_entry")
    if isinstance(entry, dict):
        options = entry.get("options") or {}
        conversation = options.get("conversation") or {}
        should = conversation.get("should_expose")
        if should is not None:
            value = {"conversation": bool(should)}
            if inner.get("exposed_to") != value:
                inner["exposed_to"] = value
                changed = True
            if entry.get("exposed_to") != value:
                entry["exposed_to"] = value
                changed = True

    if "warnings" in inner:
        inner.pop("warnings")
        changed = True
    return changed


def fix(obj):
    """Правит ответ и возвращает (объект, был ли изменён)."""
    if not isinstance(obj, dict):
        return obj, False
    result = obj.get("result") or {}
    content = result.get("content")
    if not isinstance(content, list):
        return obj, False
    changed = False
    changed_index = None
    for index, block in enumerate(content):
        if not isinstance(block, dict):
            continue
        text = block.get("text")
        if not isinstance(text, str) or not text.lstrip().startswith("{"):
            continue
        try:
            inner = json.loads(text)
        except Exception:
            continue
        if patch_inner(inner):
            block["text"] = json.dumps(inner, ensure_ascii=False)
            changed = True
            changed_index = index
    # structuredContent дублирует первый content-блок. Синхронизируем только
    # если правили именно его: иначе можно подменить данные чужим блоком.
    if changed and changed_index == 0 and isinstance(result.get("structuredContent"), dict):
        try:
            result["structuredContent"] = json.loads(content[0]["text"])
        except Exception:
            pass
    return obj, changed


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _fail(self, code):
        self.close_connection = True
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _relay(self, method):
        raw_length = self.headers.get("Content-Length") or "0"
        try:
            length = int(raw_length)
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY:
            log("!!! отклонено тело запроса: Content-Length=" + raw_length)
            self._fail(413)
            return
        body = self.rfile.read(length) if length else b""
        log("\n>>> " + method + " " + self.path + "\n" + body.decode("utf-8", "replace")[:3000])
        headers = {k: v for k, v in self.headers.items() if k.lower() in PASS_HEADERS}
        req = urllib.request.Request(UPSTREAM, data=body or None, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                raw = resp.read()
                code = resp.status
                ctype = resp.headers.get("Content-Type", "")
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            code = exc.code
            ctype = exc.headers.get("Content-Type", "")
        except Exception as exc:
            log("!!! upstream error: " + repr(exc))
            self._fail(502)
            return
        out = raw
        try:
            obj = to_obj(raw, ctype)
            if obj is not None:
                obj, changed = fix(obj)
                out = json.dumps(obj, ensure_ascii=False).encode()
                log("<<< " + str(code) + " fixed=" + str(changed))
        except Exception as exc:
            log("<<< " + str(code) + " (без разбора: " + repr(exc) + ")")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def do_POST(self):
        self._relay("POST")

    def do_GET(self):
        self._relay("GET")


def main():
    if not UPSTREAM:
        raise SystemExit("MCP_UPSTREAM не задан: проверьте ~/.mcp-proxy.env")
    log("=== proxy start v" + ADAPTER_VERSION + ", listen=" + BIND + ":" + str(PORT) + ", upstream=" + UPSTREAM)
    ThreadingHTTPServer(LISTEN, Handler).serve_forever()


if __name__ == "__main__":
    main()
