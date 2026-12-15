# Hướng Dẫn Dự Án & Luồng Hoạt Động Chung — Biểu Đồ Chứng Khoán DSA

**Nhóm 4 thành viên:** Hưng · Phát · Dũng · Nam (Nhóm trưởng)  
*(Tài liệu chung cho cả nhóm xem toàn cảnh hệ thống. Từng bạn có thêm file PDF riêng trong `docs/pdf_rieng/` chỉ ghi đúng phần của mình.)*

---

## 1. Ý Tưởng Ban Đầu Của Dự Án (Project Idea)

**Ứng dụng này làm gì?**  
Đây là một phần mềm **xem biểu đồ chứng khoán trên máy tính** (tương tự TradingView):
1. **Đưa dữ liệu vào:** Người dùng chọn một **file CSV** chứa lịch sử giá cổ phiếu (mỗi dòng là 1 cây nến gồm 6 thông tin: *Thời gian, Giá mở cửa, Giá cao nhất, Giá thấp nhất, Giá đóng cửa, Khối lượng*).
2. **Hiển thị & Tương tác:** App vẽ các dòng đó thành **biểu đồ nến** lên màn hình. Người dùng có thể **kéo qua lại**, **phóng to** để soi kỹ từng cây nến, hoặc **thu nhỏ** để nhìn toàn cảnh hàng nghìn cây nến.
3. **Chế độ Phát lại (Replay):** Thay vì hiện sẵn toàn bộ lịch sử cùng lúc, người dùng có thể bấm **Play** để **xem lại thị trường chạy từng cây nến một** (cây 1 hiện ra → cây 2 → cây 3... giống như đang xem sàn giao dịch trực tiếp; khi đang chạy tới phút thứ 10 thì biểu đồ chỉ tính toán và hiển thị từ phút 1 đến phút 10, chưa hiện các cây phía sau).

**Tại sao phải dùng Cấu trúc dữ liệu & Thuật toán (DSA)?**  
Nếu chỉ có vài chục cây nến thì làm cách thông thường vẫn chạy được. Nhưng khi bỏ file **10.000 cây nến** vào rồi kéo chuột, phóng to và phát lại liên tục, cách làm thường sẽ bị **giật lag, tốn bộ nhớ và vẽ chồng đè kín màn hình**. Vì vậy cả nhóm chia nhau 4 phần để app chạy **chính xác và nhanh gấp ~40 lần**.

> **Lưu ý nhanh:** Dự án viết 100% bằng **Python**, **KHÔNG dùng Quadtree** và **KHÔNG dùng LTTB** (bỏ qua các file 0 dòng trong repo). Dữ liệu mặc định trong repo là dữ liệu giả lập cố định để test và đo tốc độ công bằng trên mọi máy; app vẫn mở được trực tiếp bất kỳ file CSV chứng khoán thật nào đúng 6 cột `timestamp,open,high,low,close,volume`.

---

## 2. Sơ Đồ Tổng Quan (Nhìn 5 Giây Là Hiểu)

### Sơ đồ 1: Dữ liệu đi từ File CSV ra Màn hình qua 4 thành viên

```mermaid
flowchart LR
    A["File dữ liệu CSV<br/>(nhiều dòng giá cổ phiếu)"]
    B["1. HƯNG<br/>Đọc file, lọc dòng lỗi<br/>+ Giữ bảng 20 nến mới nhất"]
    C["4. NAM<br/>Điều khiển nút Play<br/>(phát từng cây, nối cả nhóm)"]
    D["2. PHÁT<br/>Xây cây tìm nhanh<br/>giá Cao nhất / Thấp nhất"]
    E["3. DŨNG<br/>Vẽ nến lên màn hình<br/>+ Gom nến khi quá chật"]

    A --> B --> C --> D --> E
```

### Sơ đồ 2: Dữ liệu nằm ở đâu trong hệ thống?

```mermaid
flowchart TD
    FILE["File CSV<br/>(Bảng giá lịch sử)"] -->|"Hưng đọc từng dòng"| NEN["1 Cây nến<br/>(Giờ, Mở, Cao, Thấp, Đóng, Khối lượng)"]

    NEN -->|"Lưu toàn bộ lịch sử"| KHO["Kho dữ liệu của NAM<br/>(khi bấm Play mới mở dần từng cây)"]
    KHO -->|"Chỉ giữ 20 cây gần nhất"| BANG["Bảng 20 nến mới của HƯNG<br/>(đầy 20 thì đè lên cây cũ nhất)"]
    KHO -->|"Gom thành các nhánh cây"| CAY["Cây tìm nhanh của PHÁT<br/>(nhớ sẵn Đỉnh, Đáy, Tổng khối lượng)"]
    CAY -->|"Trả Đỉnh / Đáy cực nhanh"| MANHINH["Biểu đồ trên màn hình của DŨNG<br/>(zoom giữ mũi chuột + gom nến khi chật)"]
```

---

## 3. Người Dùng Bấm Gì Trên App → Ai Nhảy Ra Xử Lý?

| Người dùng làm gì trên App? | Chuyện gì xảy ra nếu làm cách thường? | Ai nhảy ra xử lý? |
| --- | --- | --- |
| **1. Bấm mở file CSV** | File bị thiếu số, giá sai quy tắc → App lỗi / sập | **Hưng** kiểm tra từng dòng (`O(N)`), sai dòng nào báo đúng dòng đó |
| **2. Bấm Play (phát lại từng cây)** | Bảng 20 nến mới bị chậm khi xóa đầu; thêm nến mới phải tính lại từ đầu | **Nam** mở dần từng cây + đưa vào **bảng vòng của Hưng** (`O(1)`) & cập nhật **cây của Phát** (`O(log N)`) |
| **3. Kéo chuột / Phóng to** | Mỗi lần nhích chuột phải dò lại từ đầu để tìm giá cao/thấp nhất → giật lag | **Dũng** tính đang xem đoạn nào (`O(1)`) rồi **hỏi Cây của Phát** (`O(log N)`) → có ngay giá cao/thấp nhất |
| **4. Thu nhỏ xem 10.000 nến** | 10.000 cây đè lên màn hình 800px → đen kịt & đơ máy | **Dũng** gom nhiều nến thành 1 nến đại diện (hỏi đỉnh/đáy từ **Cây của Phát**) → vẽ chỉ ~300 cây sắc nét (`O(G log N)`) |

---

## 4. Phân Công, Chủ Đề Cần Học & File PDF Riêng Của 4 Thành Viên

| Thành viên | Chỉ cần hiểu đúng 1 câu này | Chủ đề cần học (Learn / Keywords) | File PDF Riêng |
| --- | --- | --- | --- |
| **1. Hưng** | *"Em lọc file CSV sạch sẽ, rồi dùng vòng tròn 20 ghế để giữ 20 nến mới nhất — đầy thì đè lên ghế cũ nhất."* | **Ring Buffer (Circular Array)** | [01_Hung_CSV_va_RingBuffer.pdf](pdf_rieng/01_Hung_CSV_va_RingBuffer.pdf) |
| **2. Phát** | *"Em gom cặp các cây nến thành cái cây như bảng đấu loại trực tiếp để tìm Đỉnh/Đáy cực nhanh thay vì đếm từng cây."* | **Segment Tree (Range Min / Max / Sum)** | [02_Phat_SegmentTree_va_Oracle.pdf](pdf_rieng/02_Phat_SegmentTree_va_Oracle.pdf) |
| **3. Dũng** | *"Em giữ cây nến dưới mũi chuột đứng yên khi phóng to; khi màn hình quá chật (10.000 nến), em gom nhiều cây thành 1 cây bằng cách hỏi Cây của Phát."* | **World-to-Screen Coordinate Mapping & OHLCV Aggregation** | [03_Dung_ToaDo_va_GopOHLCV.pdf](pdf_rieng/03_Dung_ToaDo_va_GopOHLCV.pdf) |
| **4. Nam** | *"Em là người điều khiển nút Play, nối 3 bạn lại với nhau, nhận nến mới theo 3 luật (mới→thêm, trùng giờ→sửa, cũ→bỏ), rồi chạy đua chứng minh nhanh hơn 40 lần."* | **Incremental Stream Replay & Complexity Benchmarking** | [04_Nam_Replay_va_Benchmark.pdf](pdf_rieng/04_Nam_Replay_va_Benchmark.pdf) |

---

## 5. Kết Quả Đua Tốc Độ Thực Đo (Benchmark) & Lịch Trình 10–15 Phút

So sánh 300 lần truy vấn đoạn ngẫu nhiên giữa **Cây của Phát (`SegmentTree`)** và **Duyệt vòng lặp thường (`scan_range`)**:
- **500 nến:** `0.69 ms` vs `2.85 ms` → **nhanh hơn 4.1 lần** (khớp 100%)
- **2.000 nến:** `0.90 ms` vs `9.74 ms` → **nhanh hơn 10.9 lần** (khớp 100%)
- **10.000 nến:** `1.27 ms` vs `50.44 ms` → **nhanh hơn 39.9 lần** (khớp 100%)

### Lịch trình thuyết trình
1. **0:00 – 0:30 (Nam):** Nêu ý tưởng dự án & sơ đồ 4 người.
2. **0:30 – 3:00 (Hưng):** Đọc CSV + Ring Buffer → tab **1. Hưng**, bấm **Replay Mode → Play**.
3. **3:00 – 6:00 (Phát):** Segment Tree + Oracle → tab **2. Phát**, zoom/pan xem `MATCH ✓` & bấm **Live Update**.
4. **6:00 – 9:00 (Dũng):** Zoom giữ chuột + Gộp nến → tab **3. Dũng**, chọn **Synthetic (10,000)** xem gộp rồi zoom về `1x`.
5. **9:00 – 13:00 (Nam):** 3 luật nhận nến (**Live Update** + **Stale Tick**) + bấm **Run Benchmark** chứng minh ~40x + Q&A.

### Lệnh chạy nhanh trên máy (từ `/home/nam/Downloads/DSA`)
```bash
source .venv/bin/activate
python -m src.main --csv tests/fixtures/candles_m2_100.csv   # Mở app demo 100 nến
python -m src.main --synthetic 10000                         # Mở app demo 10.000 nến
python -m benchmarks.benchmark_queries                       # Chạy bảng đua tốc độ trên terminal
```
