# Độ trễ: gọi tool trực tiếp (local) so với qua MCP (MA5)

- Thời điểm: 03/12/2026 13:28 | Model: `gemini-3.5-flash-lite` | dữ liệu mẫu standard, DEMO_DATE 2026-11-20T08:00 | server MCP: tiến trình con stdio `python -m mcp_server.server`, giữ 1 phiên

## 1. Gọi tool thuần (không có Gemini)

| Tool | Local (ms) | MCP (ms) | Chênh (ms) |
|---|---|---|---|
| check_inventory_fefo | 1.9 | 5.0 | +3.1 |
| calc_preorder_demand | 1.8 | 5.1 | +3.4 |
| check_delayed_po | 2.1 | 4.5 | +2.4 |
| compare_suppliers | 1.3 | 3.4 | +2.1 |

Trung bình 10 lần mỗi tool, sau khi phiên MCP đã mở.

## 2. Trả lời 10 câu chat (có Gemini)

| Chế độ | Trung bình (s) | Nhỏ nhất (s) | Lớn nhất (s) | Số câu dùng câu dự phòng |
|---|---|---|---|---|
| local | 4.27 | 1.58 | 23.42 | 2/10 |
| mcp | 3.55 | 1.47 | 17.89 | 1/10 |

Chênh lệch trung bình mỗi câu: -0.72 s (phần lớn thời gian là Gemini; lớp MCP chỉ thêm vài mili giây mỗi lần gọi tool).

| Câu hỏi | Local (s) | MCP (s) | Số tool |
|---|---|---|---|
| Kem tươi còn bao nhiêu, lô nào sắp hết hạn? | 2.19 | 1.47 | 1 / 1 |
| 3 ngày tới cần bao nhiêu bơ lạt cho đơn khách đã đặt? | 1.91 | 1.60 | 1 / 1 |
| Nhà cung cấp nào bán kem tươi rẻ nhất? | 1.61 | 1.62 | 2 / 1 |
| Có PO nào đang giao trễ không? | 1.58 | 1.78 | 1 / 1 |
| Bột mì còn mấy lô? | 1.82 | 1.51 | 1 / 1 |
| Mascarpone còn bao nhiêu? | 1.60 | 1.59 | 1 / 1 |
| So sánh nhà cung cấp bơ lạt giúp mình | 1.95 | 17.89 | 2 / 2 |
| Trứng gà còn đủ dùng 3 ngày không? | 23.42 | 3.23 | 5 / 4 |
| Kem tươi bảo quản thế nào? | 4.93 | 3.06 | 1 / 1 |
| Lô kem tươi nào phải dùng trước? | 1.68 | 1.75 | 1 / 1 |
