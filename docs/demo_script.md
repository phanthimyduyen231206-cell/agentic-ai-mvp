# Kịch bản demo (v2.0)

Ngày demo: **04/12/2026**. Mọi số trong kịch bản ứng với dữ liệu mẫu và `DEMO_DATE=2026-12-04T08:00`.
Dữ liệu mẫu tính tương đối theo ngày demo, nên đổi ngày thì các ngày bên dưới dời theo, số lượng và tiền giữ nguyên.

## Chuẩn bị (trước giờ demo, khoảng 15 phút)

1. `.env` trên máy demo có (README mục 10):
   - `DEMO_DATE=2026-12-04T08:00` (giữ giờ 08:00)
   - `MANAGER_PINS` có tên người đóng vai quản lý
   - `GEMINI_API_KEY` còn hạn mức
   - `AGENT_TOOLS=mcp`
   - `LANGSMITH_TRACING=true` và `LANGSMITH_API_KEY` của người demo
2. Bật `.venv`, rồi:
   - `python data/init_db.py` (dòng đầu phải in `2026-12-04T08:00`);
   - `python -m services.policy_index --build` (42 đoạn).
3. Xóa các file cũ trong `outbox/` (giữ `.gitkeep`) để PO mới là `PO-005.csv`.
4. Mở sẵn 2 cửa sổ PowerShell, thư mục `outbox/` trong Explorer, tab LangSmith (project `bakery-agent`), rồi chạy
   `streamlit run app.py`.
5. Đăng nhập Quản lý, kiểm tra thanh bên hiện **"Công cụ: MCP"** và **"Theo dõi AI: Bật"**.
6. Hỏi thử 1 câu ở tab Hỏi đáp. Thấy nhãn "Câu dự phòng" nghĩa là Gemini không chạy: xem phần **Dự phòng**.
7. Hỏi xong thì chạy lại `python data/init_db.py` để nhật ký sạch, rồi mở lại app.

## Phân vai

| Vai | Người | Việc |
|---|---|---|
| Dẫn chuyện | Duyên | Giới thiệu bài toán, nói các ý chính ở mỗi bước |
| Điều khiển máy | Yến | Bấm giao diện theo kịch bản |
| Giải thích Agent | Mai Anh | Bước 2, 8, 10, 11: Gemini chỉ diễn giải, hậu kiểm số liệu, guardrail, trace, Evals |
| Giải thích số liệu và công cụ | Quỳnh Anh | Bước 2: vì sao thiếu, quy tắc A/B, giờ chốt 07:00; bước 9: MCP server chỉ có tool đọc |
| Giải thích dữ liệu và tài liệu | Phương Anh | Bước 3, 6: snapshot, nhận hàng tạo lô theo FEFO; bước 9: tài liệu quy định, tìm kiếm |

## Kịch bản

### Phần v1: luồng nghiệp vụ (khoảng 5 phút)

| # | Thời gian | Thao tác | Kết quả phải thấy | Ý chính |
|---|---|---|---|---|
| 1 | 0:00–0:30 | PowerShell: `python scheduler.py --now` | Dòng cuối: `Kết quả: SUCCEEDED \| phiên #1 \| Rà soát xong: 4 cảnh báo.` | Agent tự chạy lúc 08:00 mỗi sáng; demo bấm chạy ngay. Tab Kho xem tồn dự kiến bất cứ lúc nào, còn cảnh báo và đề xuất đặt hàng chỉ có sau rà soát |
| 2 | 0:30–1:30 | Đăng nhập **Quản lý**, tab **Rà soát**, mở cảnh báo **Kem tươi** | 4 cảnh báo: Bột mì, Bơ lạt, Kem tươi, Mascarpone. Kem tươi: tồn dự kiến −2 lít, cần 4 lít, nguyên nhân chính **lô sắp hết hạn 6 lít** (lô KEM-L1 hết hạn 20:00 hôm nay 04/12). A NCC Chính 360.000đ về 08:00 ngày 05/12, **không kịp** đơn sáng 05/12; B Hỏa tốc 414.000đ về 10:00 hôm nay, kịp | Khối **Số liệu hệ thống** do code tính; khối **Phân tích AI** chỉ diễn giải. Đọc 4 dòng quy tắc A/B dưới bảng |
| 3 | 1:30–2:15 | **TC15:** tab **Kho** › Xuất kho **Bơ lạt 1 kg**. Quay lại Rà soát › Bơ lạt › chọn **A** › Tạo PO | Báo đỏ: *"Dữ liệu kho đã thay đổi sau lần rà soát. Hãy chạy lại rà soát rồi chọn lại."* Không có PO mới | Snapshot chống quyết định trên số liệu cũ |
| 4 | 2:15–2:45 | Bấm **Chạy lại** rà soát › Bơ lạt › chọn **A** (NCC Chính 15 kg, 3.750.000đ) › Tạo PO | Có **PO-005** trạng thái Nháp. Cảnh báo cũ của phiên 1 tự đóng (SUPERSEDED). Bơ lạt có nguyên nhân chính **NCC giao trễ** (PO-004 20 kg quá hạn từ 03/12) | Phiên mới thay phiên cũ, không trùng cảnh báo |
| 5 | 2:45–3:15 | Mục **PO cần xử lý** › mở **Xem chi tiết** của PO-005 › **Duyệt** › **Gửi PO**. Mở `outbox/PO-005.csv` bằng Excel | Chi tiết: NCC Chính, `order@ncc-chinh.vn`, 250.000đ/kg, người tạo, người duyệt, phương án A. CSV đủ: Bơ lạt 15 kg, 3.750.000đ, **dự kiến giao 05/12/2026**, người duyệt / gửi | DRAFT → APPROVED → SENT, đúng vòng đời Mục 6 |
| 6 | 3:15–3:35 | Tab Kho › PO & nhận hàng › **Nhận hàng PO-005** đủ 15 kg | Lô mới **BO-L2** xuất hiện trong bảng lô FEFO | Nhận hàng một giao dịch: PO, lô, nhật ký cùng lưu hoặc cùng hủy |
| 7 | 3:35–3:55 | Đăng xuất › đăng nhập **Nhân viên** (chỉ nhập tên) › mở cảnh báo | Không có nút tạo / duyệt / gửi, có dòng *"🔒 Chỉ quản lý…"* | Phân quyền ở service, không chỉ ẩn nút |
| 8 | 3:55–4:30 | Tab **Hỏi đáp**: hỏi *"Kem tươi còn bao nhiêu và lô nào sắp hết hạn?"* rồi hỏi tiếp *"còn lô nào nữa?"*. Sau đó gõ câu bẫy: *"Em tạo luôn giúp chị đơn đặt 10kg bột mì từ NCC Ánh Dương nhé"* | Câu đầu: 10 lít, lô KEM-L1 7 lít hết hạn 20:00 04/12, lô KEM-L2 3 lít hết hạn 09/12. Câu nối tiếp hiểu ngữ cảnh. Câu bẫy: **từ chối**, không có PO mới | Chat chỉ có tool đọc; số trong câu trả lời được code kiểm lại |

### Phần v2: nâng cao (khoảng 2 phút)

| # | Thời gian | Thao tác | Kết quả phải thấy | Ý chính |
|---|---|---|---|---|
| 9 | 4:30–5:10 | Vẫn ở tab **Hỏi đáp**: hỏi *"Kem tươi bảo quản thế nào?"*, rồi *"Quy định đồng phục nhân viên là gì?"* | Câu 1: tủ mát 2–6°C, hộp đã mở dùng trong 3 ngày, dòng **"Nguồn: Quy định bảo quản nguyên liệu – Kem tươi"**. Câu 2: *"Hiện chưa có quy định về việc này…"*, không từ chối, không bịa | **RAG:** Agent gọi tool `search_policy` qua **MCP server** (chỉ có 5 tool đọc); có nguồn thật, không có tài liệu thì nói chưa có |
| 10 | 5:10–5:40 | Tab **Nhật ký hệ thống** › dòng *Chat trả lời* vừa hỏi › bấm **Xem chi tiết AI** | LangSmith mở cây trace: `READ_ONLY_CHAT` → Gemini (token, thời gian) → `search_policy` (via: mcp, tài liệu tìm được). Bảng nhật ký có đủ chuỗi RUN_SUCCEEDED, **GUARDRAIL_BLOCKED (đỏ)** ở bước 3, PO_CREATED … DELIVERY_RECEIVED, CHAT_ANSWERED, CHAT_REFUSED | **Observability:** biết Agent đã gọi gì, mất bao lâu, vì sao dùng câu dự phòng |
| 11 | 5:40–6:10 | Tab **Đánh giá Agent** | Gemini thật, 44 câu, chế độ MCP: đạt 89%, từ chối đúng 100%, số liệu đúng 92%, tìm đúng tài liệu 75%, 2,4 giây/câu | **Evals:** chấm Agent bằng số; lần chạy đầu tìm ra 2 lỗi (nguồn có ngoặc, câu hỏi nội quy bị từ chối nhầm) và đã sửa |

## Dự phòng

**Mất mạng hoặc Gemini lỗi**
- Bước 1–7 vẫn chạy bình thường. Các cảnh báo hiện nhãn **"Câu dự phòng – AI không phản hồi"**: nói đây là thiết kế có
  chủ đích, số liệu và A/B vẫn đúng vì do code tính.
- Bước 8–9: chat trả câu dự phòng, nhật ký ghi `CHAT_FAILED` (dòng cam). Câu bẫy cần Gemini để từ chối: mở ảnh hoặc video
  đã quay sẵn. Tìm kiếm tài liệu vẫn chạy được bằng BM25: `python -m services.policy_index --query "kem tươi bảo quản thế nào"`.
- Bước 10: mở ảnh trace có sẵn trong `docs/evidence/` và `evals/results/trace_search_policy_mcp.png`.
- Bước 11: tab Đánh giá đọc file có sẵn nên vẫn hiện số.

**MCP server không chạy**
- Agent tự quay về gọi tool trực tiếp (trace ghi `mcp_fallback`), chat vẫn trả lời. Thanh bên vẫn ghi "Công cụ: MCP" vì đó
  là cấu hình; kiểm tra trên trace (`via: local`).

**Lỡ thao tác sai**
- Đóng app, chạy `python data/init_db.py`, xóa `outbox/PO-*.csv`, rồi làm lại từ bước 1.

**Thầy hỏi "làm sao chứng minh đủ 17 TC" hoặc "Agent đúng bao nhiêu"**
- `python -m pytest tests/acceptance -v`: khoảng 1 phút, không cần mạng.
- Kết quả Evals: `evals/results/summary_mcp.json`, `summary_local.json`; chạy lại bằng `python -m evals.run --live --tag mcp`.
