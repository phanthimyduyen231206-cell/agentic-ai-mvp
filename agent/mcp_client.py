"""MCP client của Agent (v2 – MA5): gọi 5 tool đọc qua giao thức MCP thay vì gọi hàm trực tiếp.

Chủ file: Mai Anh. Dùng trong agent/core_agent.py khi AGENT_TOOLS=mcp (mặc định local).

Giữ MỘT phiên kết nối cho cả tiến trình (giao ước G3):
- Thư viện mcp chạy async, còn Streamlit chạy lại cả script mỗi lần bấm. Vì vậy client sống ở mức module
  (get_client() trả cùng một đối tượng cho mọi lượt), chạy event loop riêng trong một luồng nền.
  Hàm gọi tool đồng bộ gửi việc vào loop đó (asyncio.run_coroutine_threadsafe) và chờ tối đa
  CALL_TIMEOUT giây. Module chỉ import một lần trong tiến trình Streamlit nên không cần st.cache_resource.
- Server: tiến trình con `python -m mcp_server.server` (stdio), mở một lần, đóng khi thoát (atexit).
- Kết nối lỗi / quá CALL_TIMEOUT: hủy phiên (lần sau mở lại) và báo lỗi MCPUnavailable để core_agent
  chuyển sang tool local, ghi trace "mcp_fallback".

Kết quả tool: dict của hàm gốc đi qua MCP dưới dạng JSON trong nội dung chữ → json.loads(content[0].text)
(ưu tiên structured_content nếu server có trả). Thư viện mcp 2.x: lớp server là MCPServer (không còn FastMCP),
requirements ghim mcp==2.3.0.
"""

from __future__ import annotations

import asyncio
import atexit
import json
import logging
import os
import sys
import threading
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
CALL_TIMEOUT = 10.0      # giây chờ mỗi lần gọi tool / mở kết nối
CONNECT_TIMEOUT = 20.0   # mở tiến trình server lần đầu (import thư viện) có thể chậm hơn

_JSON_TO_GEMINI = {"string": "STRING", "integer": "INTEGER", "number": "NUMBER", "boolean": "BOOLEAN",
                   "array": "ARRAY", "object": "OBJECT"}


class MCPUnavailable(RuntimeError):
    """Không gọi được server MCP (chưa cài mcp, server lỗi, quá giờ). core_agent sẽ dùng tool local."""


def tools_mode() -> str:
    """AGENT_TOOLS=local|mcp (giao ước G1). Giá trị lạ → local."""
    mode = (os.getenv("AGENT_TOOLS") or "local").strip().lower()
    return mode if mode in ("local", "mcp") else "local"


def server_params() -> Any:
    """Lệnh mở server: python -m mcp_server.server, chạy ở thư mục gốc repo, kế thừa biến môi trường
    (BAKERY_DB_PATH, DEMO_DATE… để server đọc đúng database như app)."""
    from mcp import StdioServerParameters

    return StdioServerParameters(command=sys.executable, args=["-m", "mcp_server.server"],
                                 cwd=str(ROOT), env=dict(os.environ))


def _parse_result(result: Any) -> dict:
    """CallToolResult → dict như tool local."""
    structured = getattr(result, "structured_content", None)
    if isinstance(structured, dict) and structured:
        data = structured.get("result", structured) if set(structured) == {"result"} else structured
        if isinstance(data, dict):
            return data
    content = getattr(result, "content", None) or []
    text = getattr(content[0], "text", None) if content else None
    if getattr(result, "is_error", False):
        return {"ok": False, "error_code": "MCP_TOOL_ERROR", "message": str(text or "Lỗi từ server MCP")[:300]}
    try:
        data = json.loads(text) if text is not None else None
    except (TypeError, ValueError):
        return {"ok": False, "error_code": "MCP_BAD_RESULT", "message": "Kết quả MCP không phải JSON"}
    return data if isinstance(data, dict) else {"ok": True, "result": data}


def _schema_type(prop: dict, fallback: str | None) -> str:
    typ = prop.get("type")
    if typ is None:  # Optional[...] → anyOf [{type: x}, {type: null}]
        typ = next((p.get("type") for p in prop.get("anyOf") or [] if p.get("type") not in (None, "null")), None)
    if typ is not None:
        return _JSON_TO_GEMINI.get(typ, "STRING")
    if fallback:
        return fallback
    default = prop.get("default")  # hàm gốc không chú thích kiểu: suy từ giá trị mặc định (days=3 → INTEGER)
    if isinstance(default, bool):
        return "BOOLEAN"
    if isinstance(default, int):
        return "INTEGER"
    if isinstance(default, float):
        return "NUMBER"
    return "STRING"


def declaration_from_schema(description: str, schema: dict | None, fallback: dict | None = None) -> dict:
    """input_schema (JSON Schema) của tool MCP → khai báo hàm Gemini dạng core_agent._TOOL_DECLARATIONS.

    fallback: khai báo cố định cùng tên (nếu có) để lấy mô tả tiếng Việt của từng tham số và kiểu khi schema thiếu.
    Danh sách tham số và tham số bắt buộc luôn theo server.
    """
    schema = schema or {}
    known = (fallback or {}).get("properties") or {}
    props = {}
    for key, prop in (schema.get("properties") or {}).items():
        typ_fb, desc_fb = known.get(key, (None, None))
        props[key] = (_schema_type(prop, typ_fb), desc_fb or prop.get("description") or prop.get("title") or key)
    return {"description": description or (fallback or {}).get("description", ""),
            "properties": props, "required": list(schema.get("required") or [])}


class MCPToolClient:
    """Một phiên MCP sống trong luồng nền. Dùng get_client() thay vì tạo trực tiếp (trừ trong test)."""

    def __init__(self, target: Any = None, call_timeout: float = CALL_TIMEOUT,
                 connect_timeout: float = CONNECT_TIMEOUT) -> None:
        self._target = target           # None → mở tiến trình con stdio; test truyền server trong tiến trình
        self.call_timeout = call_timeout
        self.connect_timeout = connect_timeout
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._client: Any = None
        self._stop: asyncio.Event | None = None
        self._lock = threading.Lock()
        self.connect_count = 0          # số lần mở phiên (test: 5 lượt liên tiếp chỉ mở 1 lần)
        self._tools: list[Any] | None = None
        self._env_key: tuple | None = None
        self._owner_running = False

    # --- vòng đời ------------------------------------------------------------
    def _ensure_loop(self) -> asyncio.AbstractEventLoop:
        if self._loop is None or self._loop.is_closed():
            self._loop = asyncio.new_event_loop()
            self._thread = threading.Thread(target=self._loop.run_forever, name="mcp-client-loop", daemon=True)
            self._thread.start()
        return self._loop

    async def _owner(self, ready: asyncio.Future) -> None:
        """Task giữ phiên: vào/ra `async with Client` trong cùng một task như thư viện yêu cầu."""
        from mcp import Client

        self._stop = asyncio.Event()
        self._owner_running = True
        try:
            async with Client(self._target if self._target is not None else server_params()) as client:
                self._client = client
                if not ready.done():
                    ready.set_result(True)
                await self._stop.wait()
        except BaseException as exc:  # noqa: BLE001
            if not ready.done():
                ready.set_exception(exc)
            else:
                logger.warning("Phiên MCP kết thúc: %s", exc)
        finally:
            self._client = None
            self._owner_running = False

    @staticmethod
    def _current_env_key() -> tuple:
        """Biến quyết định server đọc database nào; đổi thì phải mở lại tiến trình server."""
        return tuple(os.getenv(k) for k in ("BAKERY_DB_PATH", "DEMO_DATE"))

    def connect(self) -> None:
        with self._lock:
            if self._client is not None and self._target is None and self._env_key != self._current_env_key():
                self._reset()  # database / giờ demo đã đổi (vd giữa 2 test) → mở lại server với biến mới
                self._wait_closed()
            if self._client is not None:
                return
            loop = self._ensure_loop()

            async def start() -> None:
                ready = loop.create_future()
                loop.create_task(self._owner(ready))
                await asyncio.wait_for(ready, timeout=self.connect_timeout)

            try:
                asyncio.run_coroutine_threadsafe(start(), loop).result(timeout=self.connect_timeout + 1)
            except Exception as exc:  # noqa: BLE001
                self._reset()
                raise MCPUnavailable(f"Không mở được server MCP: {type(exc).__name__}: {exc}"[:300]) from exc
            self.connect_count += 1
            self._tools = None
            self._env_key = self._current_env_key()

    def _reset(self) -> None:
        """Hủy phiên hiện tại; lượt gọi sau sẽ mở lại."""
        loop, stop = self._loop, self._stop
        self._client = None
        if loop is not None and not loop.is_closed() and stop is not None:
            loop.call_soon_threadsafe(stop.set)

    def _wait_closed(self, timeout: float = 5.0) -> None:
        """Chờ task giữ phiên đóng hẳn (tiến trình server cũ thoát) trước khi mở phiên mới."""
        import time

        end = time.monotonic() + timeout
        while self._owner_running and time.monotonic() < end:
            time.sleep(0.02)

    def close(self) -> None:
        self._reset()
        loop = self._loop
        if loop is not None and not loop.is_closed():
            loop.call_soon_threadsafe(loop.stop)
            if self._thread is not None:
                self._thread.join(timeout=5)
        self._loop = None

    @property
    def connected(self) -> bool:
        return self._client is not None

    # --- gọi ------------------------------------------------------------------
    def _run(self, coro_factory, timeout: float) -> Any:
        self.connect()
        client = self._client
        if client is None:
            raise MCPUnavailable("Phiên MCP chưa sẵn sàng")
        future = asyncio.run_coroutine_threadsafe(coro_factory(client), self._loop)
        try:
            return future.result(timeout=timeout)
        except Exception as exc:  # noqa: BLE001 – quá giờ, mất kết nối… → hủy phiên, để core_agent dùng local
            future.cancel()
            self._reset()
            raise MCPUnavailable(f"Gọi MCP lỗi: {type(exc).__name__}: {exc}"[:300]) from exc

    def list_tools(self) -> list[Any]:
        if self._tools is None or not self.connected:
            self._tools = list(self._run(lambda c: c.list_tools(), self.call_timeout).tools)
        return self._tools

    def call_tool(self, name: str, arguments: dict | None = None) -> dict:
        result = self._run(lambda c: c.call_tool(name, arguments or {}), self.call_timeout)
        return _parse_result(result)


_CLIENT: MCPToolClient | None = None
_CLIENT_LOCK = threading.Lock()


def get_client() -> MCPToolClient:
    """Client dùng chung cho cả tiến trình (app Streamlit, scheduler, script)."""
    global _CLIENT
    with _CLIENT_LOCK:
        if _CLIENT is None:
            _CLIENT = MCPToolClient()
        return _CLIENT


def set_client(client: MCPToolClient | None) -> None:
    """Test: thay client dùng chung (vd client nối server trong tiến trình)."""
    global _CLIENT
    with _CLIENT_LOCK:
        _CLIENT = client


@atexit.register
def _close_on_exit() -> None:
    client = _CLIENT
    if client is not None:
        try:
            client.close()
        except Exception:  # noqa: BLE001
            pass


class MCPTool:
    """Một tool đọc gọi qua MCP, dùng như hàm local trong bảng tool của core_agent.

    Gọi MCP lỗi thì chạy hàm local cùng tên (nếu có) và ghi lại `last_via`, `last_error` để core_agent
    ghi trace ("via" và bước "mcp_fallback").
    """

    def __init__(self, name: str, client: MCPToolClient, local_fn: Any = None) -> None:
        self.__name__ = name
        self.name = name
        self.client = client
        self.local_fn = local_fn
        self.last_via = "mcp"
        self.last_error: str | None = None

    def __call__(self, **arguments: Any) -> dict:
        self.last_error = None
        try:
            result = self.client.call_tool(self.name, arguments)
            self.last_via = "mcp"
            return result
        except MCPUnavailable as exc:
            self.last_error = str(exc)
            if self.local_fn is None:
                self.last_via = "mcp"
                return {"ok": False, "error_code": "MCP_UNAVAILABLE", "message": "Không gọi được công cụ."}
            self.last_via = "local"
            return self.local_fn(**arguments)
