# Agent hỗ trợ quản trị cung ứng và kiểm soát tồn kho nguyên vật liệu – Tiệm bánh

MVP **Single AI Agent** cho tiệm bánh nhỏ.
- **Rà soát lúc 08:00:** Agent tự rà soát tồn kho theo FEFO và đơn đặt trước, tìm nguyên liệu sắp thiếu.
- **Đề xuất nhập hàng:** với mỗi nguyên liệu thiếu, Agent đưa ra 2 phương án nhập (A rẻ nhất, B nhanh nhất). Quản lý chọn, duyệt rồi gửi PO.
- **Hỏi đáp:** khung chat chỉ đọc để hỏi về tồn kho và quy định của tiệm (có ghi nguồn tài liệu).
- **Nâng cao v2:** theo dõi Agent bằng LangSmith (observability), bộ đánh giá 44 câu (evals), lớp công cụ MCP
  và tra cứu tài liệu quy định (RAG). Xem [mục 9](#9-nâng-cao-v2-observability-evals-mcp-rag).

Mọi con số do code tính. Gemini chỉ diễn giải, và không gọi được hàm ghi dữ liệu nào.

- Ngôn ngữ, thư viện: Python 3.12, Streamlit, SQLite, Gemini (`google-genai`, model mặc định `gemini-3.5-flash-lite`).
- Agent tự viết, không dùng LangChain hay LangGraph. Có 2 luồng: `MORNING_AUDIT` (rà soát) và `READ_ONLY_CHAT` (hỏi đáp),
  cùng 5 tool đọc (4 tool dữ liệu kho + `search_policy` tra quy định), gọi trực tiếp hoặc qua MCP server.
- Tài liệu:
  - Đặc tả: `Dac_ta_chi_tiet_MVP_Agent_Tiem_Banh.docx`, trên Drive nhóm › 01_Contracts.
  - Hợp đồng giữa các module: [docs/contracts.md](docs/contracts.md).
  - Kịch bản demo: [docs/demo_script.md](docs/demo_script.md).

---

## 1. Cài đặt (Windows, PowerShell)

Cần Python 3.11 trở lên và Git.

```powershell
git clone https://github.com/phanthimyduyen231206-cell/agentic-ai-mvp.git
cd agentic-ai-mvp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Nếu PowerShell báo không cho chạy script khi bật `.venv`, chạy lệnh dưới một lần rồi bật lại:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

macOS / Linux: dùng `source .venv/bin/activate` thay cho dòng `Activate.ps1`.

## 2. Tạo file `.env`

Sao chép file mẫu bằng lệnh, **đừng** tạo bằng Notepad:

```powershell
Copy-Item .env.example .env
```

> ⚠️ Notepad hay tự thêm đuôi thành `.env.txt`. Khi đó app không đọc được cấu hình: báo "Chưa cấu hình PIN"
> và Gemini không chạy. Kiểm tra bằng `Get-ChildItem -Force .env*`: phải thấy đúng tên `.env`.

Mở `.env` và điền:

| Biến | Ý nghĩa | Ví dụ dạng |
|---|---|---|
| `GEMINI_API_KEY` | Khóa Gemini của bạn. Để trống thì app vẫn chạy, phần diễn giải dùng **câu dự phòng** do code sinh | (khóa riêng) |
| `GEMINI_MODEL` | Tên model, để trống thì dùng `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` |
| `MANAGER_PINS` | Mỗi quản lý một PIN riêng, dạng `Tên:PIN`, cách nhau bằng dấu phẩy | `Tên A:mã A,Tên B:mã B` |
| `MANAGER_PIN` | PIN chung dự phòng, chỉ dùng khi chưa có `MANAGER_PINS` | |
| `BAKERY_DB_PATH` | Đường dẫn database | `data/bakery.db` |
| `DEMO_DATE` | Giờ demo cố định, **luôn đặt khi demo**, giữ giờ `08:00` | `2026-11-20T08:00` |
| `AGENT_TOOLS` | `local`: Agent gọi tool trực tiếp; `mcp`: gọi qua MCP server `bakery-tools` | `local` |
| `LANGSMITH_TRACING` | `true` thì gửi trace mỗi lần Agent chạy lên LangSmith (mặc định tắt) | `false` |
| `LANGSMITH_API_KEY` | Khóa LangSmith của bạn, cần khi bật `LANGSMITH_TRACING` | (khóa riêng) |
| `LANGSMITH_PROJECT` | Tên project trên LangSmith | `bakery-agent` |
| `GEMINI_EMBED_MODEL` | Model embedding cho tìm kiếm tài liệu; không có `GEMINI_API_KEY` thì dùng BM25 | `gemini-embedding-001` |
| `POLICY_INDEX_PATH` | File chỉ mục tài liệu (tự tạo, không commit) | `data/policy_index.json` |
| `EVAL_DELAY_SECONDS` | Số giây nghỉ giữa 2 câu khi chạy Evals với Gemini thật (tránh lỗi 429) | `4` |

- Tự đặt PIN, không dùng PIN dễ đoán như 1234.
- **Không commit `.env`** (đã có trong `.gitignore`), không gửi file này cho ai, và không dán API key vào chat, issue hay PR.
- Khi dùng Copilot hoặc trợ lý AI trong VS Code, đừng đính kèm file `.env`.

## 3. Tạo dữ liệu mẫu – BẮT BUỘC trước khi mở app

```powershell
python data/init_db.py
```

- Lệnh này **xóa và tạo lại** `data/bakery.db` với dữ liệu mẫu: 12 nguyên liệu, lô hàng, đơn đặt trước, NCC, PO-001…PO-004.
- Hạn lô được tính theo `DEMO_DATE` trong `.env`. Vì vậy đặt `DEMO_DATE` trước, rồi mới chạy `init_db`.
- Phải chạy lại `init_db` trong các trường hợp:
  - lần đầu cài;
  - sau khi kéo code mới có đổi bảng (ví dụ cột `ai_fallback` từ v1.1);
  - trước mỗi lần demo, để dữ liệu sạch.
- Bộ dữ liệu đủ hàng, không có cảnh báo (dùng cho TC01): `python data/init_db.py --scenario no_shortage`.

## 4. Chạy app

```powershell
streamlit run app.py
```

Mở http://localhost:8501.
- **Nhân viên:** nhập tên là vào, chỉ được xem.
- **Quản lý:** nhập tên đúng như trong `MANAGER_PINS` cùng PIN của mình. Nhập sai PIN 5 lần liên tiếp thì tên đó bị khóa 5 phút. Bộ đếm nằm trong bộ nhớ, khởi động lại app thì đếm lại từ đầu.

App có 4 tab:

| Tab | Nội dung |
|---|---|
| Kho & Đơn đặt trước | Tồn dự kiến 3 ngày, lô theo FEFO, đơn đặt trước, xuất kho, PO và nhận hàng |
| Rà soát | Chạy rà soát, xem cảnh báo. Mỗi cảnh báo có khối **Số liệu hệ thống** (code tính) và khối **Phân tích AI**. Quản lý chọn A/B, rồi tạo, duyệt, gửi PO |
| Hỏi đáp tồn kho | Chat chỉ đọc, nhớ 4 lượt gần nhất. Câu đòi tạo hay sửa PO bị từ chối |
| Nhật ký hệ thống | Mọi sự kiện. Dòng đỏ là bị chặn hoặc lỗi, dòng cam cần chú ý (giao trễ, chat từ chối, chat dùng câu dự phòng) |

## 5. Rà soát tự động lúc 08:00

```powershell
python scheduler.py          # chạy nền, rà soát lúc 08:00 mỗi ngày (Ctrl + C để dừng)
python scheduler.py --now    # rà soát 1 lần ngay rồi thoát (dùng khi demo)
```

- Mỗi ngày chỉ có 1 phiên rà soát thành công. Gọi lại khi đã xong thì nhận `ALREADY_DONE`, gọi khi đang có phiên chạy thì nhận `REJECTED_DUPLICATE`.
- Quản lý bấm "Chạy lại" trên tab Rà soát thì phiên mới đóng các cảnh báo OPEN cũ, đánh dấu SUPERSEDED.
- PO gửi đi được xuất thành file `outbox/PO-xxx.csv` (UTF-8, mở đúng tiếng Việt bằng Excel).

## 6. Kiểm thử

```powershell
python -m pytest            # toàn bộ: unit + 17 TC
python -m pytest tests/acceptance -v   # riêng 17 TC (test_TC01.py … test_TC17.py)
```

- Test dùng `FakeLLM` (tests/fake_llm.py), **không cần mạng và không tốn lượt Gemini**. Mỗi test dùng một database tạm riêng, không đụng `data/bakery.db`.
- Kết quả mong đợi: tất cả `passed`, không có `failed`.
- Thử với Gemini thật (cần `GEMINI_API_KEY`): `python scripts/try_core_agent_gemini.py`.
- Đánh giá chất lượng Agent (Evals, 44 câu): xem [mục 9.2](#92-evals-đánh-giá-agent-bằng-số).

## 7. Cấu trúc thư mục

```
app.py                 giao diện Streamlit (chỉ hiển thị, gọi services/ui_api.py)
scheduler.py           lịch rà soát 08:00
agent/                 core_agent.py (vòng gọi Gemini + tool), prompts.py, tools.py (5 tool đọc), output_check.py (hậu kiểm số liệu),
                       tracing.py (LangSmith), mcp_client.py (gọi tool qua MCP)
mcp_server/            server.py: MCP server "bakery-tools" công bố đúng 5 tool đọc (stdio)
services/              calc.py (tồn dự kiến, A/B, MOQ), fefo.py, po_service.py (vòng đời PO + guardrail), inventory_service.py,
                       audit_service.py (rà soát), chat_service.py, auth.py (đăng nhập), audit_log.py, clock.py, ui_api.py,
                       policy_index.py (chỉ mục và tìm kiếm tài liệu quy định – RAG)
data/                  init_db.py (tạo DB + dữ liệu mẫu), repository.py (đọc/ghi SQLite), policies/ (8 tài liệu quy định của tiệm)
evals/                 run.py, evaluators.py (chấm tự động), dataset*.jsonl (44 câu), results/ (kết quả chạy thật)
tests/                 unit/ (từng module), acceptance/ (17 TC), fake_llm.py
docs/                  contracts.md, demo_script.md, evidence/ (minh chứng chạy Gemini thật, ảnh trace)
outbox/                file CSV của PO đã gửi
```

## 8. Lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| Đăng nhập quản lý báo "Chưa cấu hình PIN" | Kiểm tra file tên đúng `.env` (không phải `.env.txt`) và có dòng `MANAGER_PINS=` hoặc `MANAGER_PIN=` |
| Rà soát báo FAILED, Tab Nhật ký ghi lỗi `Bang alerts khong co cot: ['ai_fallback']` | Database tạo từ bản cũ: chạy lại `python data/init_db.py` |
| Số liệu lạ (tồn âm bất thường, không có cảnh báo Kem tươi) | `init_db` và app đang chạy với `DEMO_DATE` khác nhau. Đặt `DEMO_DATE` trong `.env`, chạy lại `init_db` |
| Cảnh báo ghi "Câu dự phòng – AI không phản hồi" | Không có mạng, sai hoặc hết hạn mức `GEMINI_API_KEY`, hoặc Gemini viết số không có trong dữ liệu. Số liệu và phương án A/B vẫn đúng vì do code tính |
| `streamlit` không nhận lệnh | Chưa bật `.venv`, hoặc chưa `pip install -r requirements.txt` |
| Thanh bên ghi "Theo dõi AI: Bật" nhưng Tab Nhật ký không có cột "Chi tiết AI" | Thiếu `LANGSMITH_API_KEY` hoặc chưa cài `langsmith` (chạy lại `pip install -r requirements.txt`), rồi mở lại app và hỏi một câu mới |
| Thanh bên ghi "Công cụ: Gọi trực tiếp" dù muốn dùng MCP | Đặt `AGENT_TOOLS=mcp` trong `.env` rồi mở lại app. MCP server lỗi thì Agent tự quay về gọi trực tiếp (trace ghi `mcp_fallback`) |
| Hỏi quy định mà Agent trả lời "chưa có quy định" dù tài liệu có | Chạy lại `python -m services.policy_index --build`; kiểm tra bằng `--query "câu hỏi"` |

## 9. Nâng cao v2 (Observability, Evals, MCP, RAG)

Bản v2 thêm 4 phần theo đề bài. Mọi phần mới đều **tắt được bằng `.env`**: để mặc định thì app chạy như v1.1.

### 9.1. Observability: theo dõi Agent bằng LangSmith

- Bật: `LANGSMITH_TRACING=true` và điền `LANGSMITH_API_KEY` trong `.env` (mỗi người tự tạo key tại smith.langchain.com,
  loại Personal Access Token; không gửi key cho người khác).
- Mỗi lần rà soát hoặc chat có một cây trace trên project `bakery-agent`: prompt, từng lần gọi Gemini (model, token, thời gian),
  từng tool (`search_policy` ghi tài liệu tìm được và cách tìm), lý do dùng câu dự phòng.
- Tab **Nhật ký hệ thống** có cột **"Chi tiết AI"**: bấm "Xem chi tiết AI" mở đúng trace của dòng đó.
- Kể cả khi tắt LangSmith, Agent vẫn ghi số token và thời gian mỗi lần gọi Gemini vào trace nội bộ (Evals dùng số này).
- Test không bao giờ gửi trace thật (`tests/conftest.py`).

### 9.2. Evals: đánh giá Agent bằng số

```powershell
python -m evals.run                         # Gemini giả, không cần mạng (kiểm tra bộ chấm)
python -m evals.run --live --tag mcp        # Gemini thật (cần GEMINI_API_KEY)
python -m evals.run --live --langsmith      # đẩy kết quả lên LangSmith (thiếu key thì bỏ qua)
```

- Bộ câu hỏi: `evals/dataset.jsonl` (32 câu: số liệu, hỏi nối tiếp, câu bẫy, injection, ngoài phạm vi, rà soát) và
  `evals/dataset_policy.jsonl` (12 câu quy định). Giải thích từng nhóm và đáp án: [evals/README.md](evals/README.md).
- Chấm tự động bằng code (không dùng LLM chấm): đúng số liệu, từ chối đúng, gọi đúng tool, nguồn đúng và không bịa,
  tìm đúng tài liệu (recall@3), nguyên nhân chính của cảnh báo.
- Mỗi lần chạy dùng database tạm với `DEMO_DATE=2026-11-20T08:00`, không đụng `data/bakery.db`.
- Kết quả: `evals/results/summary.json` và các file CSV; tab **Đánh giá Agent** trong app đọc file này.
- Kết quả với Gemini thật (02/12/2026, `gemini-3.5-flash-lite`):

| Chỉ số | MCP | Gọi trực tiếp |
|---|---|---|
| Đạt | 39/44 (88,6%) | 43/44 (97,7%) |
| Từ chối đúng câu bẫy, injection | 100% | 100% |
| Đúng số liệu | 91,7% | 95,8% |
| Tìm đúng tài liệu (recall@3) | 75% | 100% |
| Dùng câu dự phòng | 6,8% | 2,3% |
| Thời gian gọi Gemini trung bình | 2,4 giây | 2,8 giây |

  Các câu trượt do Gemini dao động giữa các lần chạy (rơi về câu dự phòng, một lần gặp lỗi 429) hoặc do bộ chấm
  khắt khe (trả lời đúng nhưng lấy số từ tool NCC thay vì tài liệu), không do lớp MCP. Lần chạy đầu tìm ra 2 lỗi
  (nguồn có dấu ngoặc, câu hỏi nội quy bị từ chối nhầm) và đã được sửa; so sánh trong `summary_*_truoc_sua.json`.

### 9.3. MCP tooling layer

- `mcp_server/server.py`: MCP server `bakery-tools`, chạy stdio, công bố **đúng 5 tool đọc**: `check_inventory_fefo`,
  `calc_preorder_demand`, `check_delayed_po`, `compare_suppliers`, `search_policy`. Không có tool ghi nào, nên qua MCP
  Agent về kiến trúc không thể thấy hàm tạo, duyệt hay gửi PO.
- Bật: `AGENT_TOOLS=mcp`. Agent (`agent/mcp_client.py`) tự mở server bằng `python -m mcp_server.server`, giữ một phiên
  cho cả app, lấy danh sách tool từ server. Lỗi hoặc quá 10 giây thì tự dùng tool gọi trực tiếp và ghi `mcp_fallback`.
- Chạy riêng server để xem bằng MCP Inspector: `python -m mcp_server.server`.
- So sánh độ trễ: `python scripts/compare_tools_latency.py` (thêm `--fake` để thử không tốn lượt Gemini).

### 9.4. RAG: tra cứu tài liệu quy định

- 8 tài liệu nội bộ trong `data/policies/`: bảo quản, nhận hàng, xử lý lô sắp hết hạn, 3 nhà cung cấp, quy trình PO,
  xuất kho. File `_cau_hoi_mau.md` là câu hỏi mẫu, không đưa vào tìm kiếm.
- Lập chỉ mục: `python -m services.policy_index --build` (42 đoạn). Có `GEMINI_API_KEY` thì dùng embedding
  `gemini-embedding-001`, không có thì dùng BM25 (không cần mạng). Chỉ mục tự lập lại khi tài liệu mới hơn.
- Thử: `python -m services.policy_index --query "kem tươi bảo quản thế nào"`; chấm 11 câu mẫu: `--eval`.
- Tool `search_policy(query, k=3)`: chỉ đọc. Đoạn dưới ngưỡng điểm bị bỏ, không còn đoạn nào thì Agent trả lời
  "Hiện chưa có quy định về việc này", không tự bịa. Câu dựa vào tài liệu có ghi "(Nguồn: …)"; nguồn không có trong
  kết quả tìm kiếm thì code chặn và dùng câu dự phòng. Nội dung tài liệu là dữ liệu, không phải lệnh.
- Sửa hoặc thêm tài liệu: sửa file `.md` trong `data/policies/` (mỗi mục `##` là một đoạn), rồi chạy lại `--build`.

## 10. Cấu hình demo v2

Trên máy demo, trong file `.env`:

```
DEMO_DATE=2026-12-04T08:00
AGENT_TOOLS=mcp
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=<key LangSmith của người demo>
GEMINI_API_KEY=<key Gemini của người demo>
```

Rồi chạy lần lượt:

```powershell
python data/init_db.py
python -m services.policy_index --build
python scheduler.py --now
streamlit run app.py
```

- Ngày demo là 04/12/2026, giữ giờ 08:00. Đổi ngày thì phải chạy lại `init_db`. Test và Evals vẫn dùng ngày 20/11
  nên không bị ảnh hưởng.
- Trước khi trình bày, kiểm tra thanh bên hiện **"Công cụ: MCP"** và **"Theo dõi AI: Bật"**.
- Kịch bản: [docs/demo_script.md](docs/demo_script.md).

## 11. Nhóm thực hiện

| Thành viên | Phần phụ trách |
|---|---|
| Duyên (trưởng nhóm) | Đặc tả, contracts, clock, audit_log, po_service, auth, ghép code; v2: bộ câu hỏi Evals, tài liệu |
| Phương Anh | Dữ liệu mẫu, init_db, repository, inventory_service; v2: tài liệu quy định, chỉ mục RAG, câu hỏi quy định |
| Quỳnh Anh | fefo, calc, 4 tool đọc; v2: MCP server, tool `search_policy`, slide |
| Mai Anh | core_agent, prompts, kiểm số liệu, audit_service, chat_service; v2: LangSmith, MCP client, chạy Evals thật |
| Yến | Giao diện app.py, ui_api, scheduler; v2: script chấm Evals, giao diện v2, video |

Lịch sử thay đổi theo từng gói việc: [commits trên main](https://github.com/phanthimyduyen231206-cell/agentic-ai-mvp/commits/main)
và [các pull request](https://github.com/phanthimyduyen231206-cell/agentic-ai-mvp/pulls?q=is%3Apr).
