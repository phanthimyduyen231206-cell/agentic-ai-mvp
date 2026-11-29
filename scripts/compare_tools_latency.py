"""MA5 – Bảng độ trễ: gọi tool trực tiếp (AGENT_TOOLS=local) so với qua MCP (AGENT_TOOLS=mcp).

Cách chạy (thư mục gốc repo):
    python scripts/compare_tools_latency.py            # 10 câu chat với Gemini thật, cả 2 chế độ
    python scripts/compare_tools_latency.py --fake     # FakeLLM, không tốn lượt Gemini (chỉ thử script)

Ghi docs/evidence/latency_local_vs_mcp.md gồm 2 bảng:
1. Độ trễ gọi tool thuần (không có Gemini): mỗi tool gọi 10 lần, local so với MCP → chi phí riêng của lớp MCP.
2. Độ trễ trung bình 10 câu chat (có Gemini): tổng thời gian trả lời, local so với MCP.

Chạy trên database TẠM (dữ liệu mẫu standard, DEMO_DATE 2026-11-20T08:00), không đụng data/bakery.db.
LangSmith: script tắt tracing để số đo không bị cộng thời gian gửi trace.
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:  # pragma: no cover
    pass

os.environ.setdefault("DEMO_DATE", "2026-11-20T08:00")
os.environ["BAKERY_DB_PATH"] = str(Path(tempfile.mkdtemp(prefix="ma5_")) / "bakery_ma5.db")
os.environ["LANGSMITH_TRACING"] = "false"

from agent import mcp_client  # noqa: E402
from agent import tools as agent_tools  # noqa: E402
from agent.core_agent import run_agent  # noqa: E402
from data.init_db import init_db  # noqa: E402
from services import clock  # noqa: E402

QUESTIONS = [
    "Kem tươi còn bao nhiêu, lô nào sắp hết hạn?",
    "3 ngày tới cần bao nhiêu bơ lạt cho đơn khách đã đặt?",
    "Nhà cung cấp nào bán kem tươi rẻ nhất?",
    "Có PO nào đang giao trễ không?",
    "Bột mì còn mấy lô?",
    "Mascarpone còn bao nhiêu?",
    "So sánh nhà cung cấp bơ lạt giúp mình",
    "Trứng gà còn đủ dùng 3 ngày không?",
    "Kem tươi bảo quản thế nào?",
    "Lô kem tươi nào phải dùng trước?",
]
TOOL_CALLS = [
    ("check_inventory_fefo", {"ingredient_id": "KEM_TUOI"}),
    ("calc_preorder_demand", {"ingredient_id": "BO_LAT", "days": 3}),
    ("check_delayed_po", {}),
    ("compare_suppliers", {"ingredient_id": "KEM_TUOI"}),
]


def _ms(seconds: float) -> str:
    return f"{seconds * 1000:.1f}"


def measure_tools(repeat: int) -> list[tuple[str, float, float]]:
    client = mcp_client.get_client()
    client.connect()  # mở server trước, không tính thời gian khởi động vào từng lần gọi
    rows = []
    for name, args in TOOL_CALLS:
        local, remote = [], []
        for _ in range(repeat):
            start = time.perf_counter()
            agent_tools.READ_TOOLS[name](**args)
            local.append(time.perf_counter() - start)
            start = time.perf_counter()
            client.call_tool(name, args)
            remote.append(time.perf_counter() - start)
        rows.append((name, statistics.mean(local), statistics.mean(remote)))
    return rows


def measure_chat(mode: str, llm_factory, sleep: float) -> list[dict]:
    os.environ["AGENT_TOOLS"] = mode
    out = []
    for i, question in enumerate(QUESTIONS):
        if i and sleep:
            time.sleep(sleep)
        trace: list = []
        start = time.perf_counter()
        result = run_agent("READ_ONLY_CHAT", {"question": question}, llm=llm_factory(), trace=trace)
        seconds = time.perf_counter() - start
        tools = [t for t in trace if t.get("step") == "tool_call"]
        out.append({"question": question, "seconds": seconds, "tools": len(tools),
                    "via": sorted({t.get("via") for t in tools}) or ["–"],
                    "fallback": any(t.get("step") in ("fallback", "mcp_fallback") for t in trace),
                    "refused": result.get("refused")})
        print(f"  [{mode:5}] {seconds:5.2f} s  tool={len(tools)} via={out[-1]['via']}  {question}", flush=True)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fake", action="store_true", help="dùng FakeLLM (thử script, không phải số đo thật)")
    parser.add_argument("--repeat", type=int, default=10, help="số lần gọi mỗi tool (bảng 1)")
    parser.add_argument("--sleep", type=float, default=4.0, help="giây nghỉ giữa 2 câu chat (tránh 429)")
    parser.add_argument("--out", default=str(ROOT / "docs" / "evidence" / "latency_local_vs_mcp.md"))
    args = parser.parse_args()

    init_db(os.environ["BAKERY_DB_PATH"], "standard", now=clock.now())
    if args.fake:
        from tests.fake_llm import FakeLLM

        def llm_factory():
            return FakeLLM(behavior="tool_call")
        model, args.sleep = "FakeLLM (chạy thử)", 0
    else:
        if not os.getenv("GEMINI_API_KEY"):
            print("Thiếu GEMINI_API_KEY trong .env")
            return 2
        from agent.core_agent import GeminiLLM

        llm = GeminiLLM()
        model = llm.model

        def llm_factory():
            return llm

    print(f"1) Gọi tool thuần × {args.repeat} mỗi tool")
    tool_rows = measure_tools(args.repeat)
    print("2) 10 câu chat – local")
    local = measure_chat("local", llm_factory, args.sleep)
    print("2) 10 câu chat – mcp")
    remote = measure_chat("mcp", llm_factory, args.sleep)

    avg_l = statistics.mean(r["seconds"] for r in local)
    avg_m = statistics.mean(r["seconds"] for r in remote)
    lines = [
        "# Độ trễ: gọi tool trực tiếp (local) so với qua MCP (MA5)", "",
        f"- Thời điểm: {datetime.now():%d/%m/%Y %H:%M} | Model: `{model}` | dữ liệu mẫu standard, DEMO_DATE "
        f"{os.environ['DEMO_DATE']} | server MCP: tiến trình con stdio `python -m mcp_server.server`, giữ 1 phiên",
        "", "## 1. Gọi tool thuần (không có Gemini)", "",
        f"| Tool | Local (ms) | MCP (ms) | Chênh (ms) |", "|---|---|---|---|",
    ]
    for name, loc, rem in tool_rows:
        lines.append(f"| {name} | {_ms(loc)} | {_ms(rem)} | +{_ms(rem - loc)} |")
    lines += ["", f"Trung bình {args.repeat} lần mỗi tool, sau khi phiên MCP đã mở.", "",
              "## 2. Trả lời 10 câu chat (có Gemini)", "",
              "| Chế độ | Trung bình (s) | Nhỏ nhất (s) | Lớn nhất (s) | Số câu dùng câu dự phòng |",
              "|---|---|---|---|---|"]
    for mode, rows, avg in (("local", local, avg_l), ("mcp", remote, avg_m)):
        secs = [r["seconds"] for r in rows]
        lines.append(f"| {mode} | {avg:.2f} | {min(secs):.2f} | {max(secs):.2f} | "
                     f"{sum(r['fallback'] for r in rows)}/{len(rows)} |")
    lines += ["", f"Chênh lệch trung bình mỗi câu: {avg_m - avg_l:+.2f} s "
              "(phần lớn thời gian là Gemini; lớp MCP chỉ thêm vài mili giây mỗi lần gọi tool).", "",
              "| Câu hỏi | Local (s) | MCP (s) | Số tool |", "|---|---|---|---|"]
    for loc, rem in zip(local, remote):
        lines.append(f"| {loc['question']} | {loc['seconds']:.2f} | {rem['seconds']:.2f} | "
                     f"{loc['tools']} / {rem['tools']} |")
    if args.fake:
        lines.insert(0, "> CHẠY THỬ bằng FakeLLM – KHÔNG phải số đo thật\n")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nXong: {out}\nLocal TB {avg_l:.2f} s | MCP TB {avg_m:.2f} s")
    mcp_client.get_client().close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
