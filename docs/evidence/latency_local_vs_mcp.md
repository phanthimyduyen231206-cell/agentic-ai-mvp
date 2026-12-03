# Độ trễ: gọi tool trực tiếp (local) so với qua MCP (MA5)

- Thời điểm: 03/12/2026 13:11 | Model: `gemini-3.8-flash` | dữ liệu mẫu standard, DEMO_DATE 2026-11-20T08:00 | server MCP: tiến trình con stdio `python -m mcp_server.server`, giữ 1 phiên

## 1. Gọi tool thuần (không có Gemini)

| Tool | Local (ms) | MCP (ms) | Chênh (ms) |
|---|---|---|---|
| check_inventory_fefo | 1.4 | 3.8 | +2.4 |
| calc_preorder_demand | 1.3 | 3.1 | +1.8 |
| check_delayed_po | 2.0 | 4.1 | +2.1 |
| compare_suppliers | 1.3 | 3.2 | +1.9 |

Trung bình 10 lần mỗi tool, sau khi phiên MCP đã mở.

## 2. Trả lời 10 câu chat (có Gemini)

| Chế độ | Trung bình (s) | Nhỏ nhất (s) | Lớn nhất (s) | Số câu dùng câu dự phòng |
|---|---|---|---|---|
| local | 61.07 | 18.14 | 189.02 | 9/10 |
| mcp | 16.21 | 15.44 | 19.19 | 10/10 |

Chênh lệch trung bình mỗi câu: -44.86 s (phần lớn thời gian là Gemini; lớp MCP chỉ thêm vài mili giây mỗi lần gọi tool).

| Câu hỏi | Local (s) | MCP (s) | Số tool |
|---|---|---|---|
| Kem tươi còn bao nhiêu, lô nào sắp hết hạn? | 189.02 | 15.98 | 0 / 0 |
| 3 ngày tới cần bao nhiêu bơ lạt cho đơn khách đã đặt? | 32.53 | 19.19 | 0 / 0 |
| Nhà cung cấp nào bán kem tươi rẻ nhất? | 93.57 | 15.46 | 0 / 0 |
| Có PO nào đang giao trễ không? | 61.73 | 15.44 | 0 / 0 |
| Bột mì còn mấy lô? | 29.23 | 15.63 | 1 / 0 |
| Mascarpone còn bao nhiêu? | 57.97 | 15.76 | 0 / 0 |
| So sánh nhà cung cấp bơ lạt giúp mình | 89.53 | 15.73 | 0 / 0 |
| Trứng gà còn đủ dùng 3 ngày không? | 19.68 | 17.71 | 0 / 0 |
| Kem tươi bảo quản thế nào? | 18.14 | 15.48 | 0 / 0 |
| Lô kem tươi nào phải dùng trước? | 19.33 | 15.72 | 0 / 0 |
