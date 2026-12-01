"""Cấu hình chung cho pytest (v2 – MA4, MA5).

Test không bao giờ gọi dịch vụ thật hay ghi đè file thật của máy, kể cả khi .env của máy có key
(agent/tracing.py và GeminiLLM gọi load_dotenv(); load_dotenv không ghi đè biến đã đặt ở đây):
- LANGSMITH_TRACING=false: không gửi trace lên LangSmith.
- GEMINI_API_KEY="": không gọi Gemini / Gemini embedding thật (services/policy_index dùng BM25).
  Test nào cần key thì tự truyền api_key hoặc tự monkeypatch.setenv.
- POLICY_INDEX_PATH: chỉ mục tài liệu ghi vào thư mục tạm của từng test, không đè data/policy_index.json.
Test cần tracing (tests/unit/test_tracing.py) tự bật lại bằng LangSmith giả.
"""
import pytest


@pytest.fixture(autouse=True)
def _no_real_services(monkeypatch, tmp_path):
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("POLICY_INDEX_PATH", str(tmp_path / "policy_index.json"))
