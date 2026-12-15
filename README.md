# Đồ án Lập trình mạng — LTM12: Đố vui trực tiếp cho cả lớp

> **Trạng thái dự án:** Chưa bắt đầu cài đặt (mới dựng khung cấu trúc, bảng phân công và checklist công việc).

## 1. Thông tin chung

| Hạng mục | Nội dung |
| :--- | :--- |
| **Mã đề tài** | `LTM12` (★★☆ Trung bình) |
| **Tên đề tài** | Đố vui trực tiếp cho cả lớp: câu hỏi đồng bộ, điểm theo tốc độ |
| **Nhóm thực hiện** | Nhóm `ZZ` *(cập nhật mã nhóm chính thức)* |
| **Cổng mặc định** | TCP `9000 + ZZ`, UDP `8000 + ZZ` |
| **Hạn nộp sản phẩm** | `21:00` thứ Năm `24/12/2026` |
| **Công nghệ bắt buộc** | Python ≥ 3.12, chỉ dùng thư viện chuẩn (`asyncio`, `socket`, `json`, `struct`, `csv`, `tkinter`, `queue`, `threading`, `argparse`, `logging`, `time`, `secrets`, `pathlib`) |
| **Repository GitHub** | https://github.com/kurunetwork/ltm12-live-quiz |

---

## 2. Cấu trúc thư mục nên dựng (dự kiến — chưa tạo mã nguồn)

```text
ltm12-live-quiz/
├── README.md                  # Tài liệu khung dự án, phân công và lệnh chạy
├── protocol.py                # Đóng khung thông điệp dùng chung: dòng JSON UTF-8 + khung nhị phân !I cho ảnh PNG
├── chat_logic.py              # Logic phòng chat kế thừa từ Bài tập 3 – 7 (tách khỏi socket)
├── quiz_logic.py              # Logic thuần của trò chơi đố vui (PIN, câu hỏi, tính điểm, BXH — không chạm socket)
├── time_sync.py               # Điểm khó: đồng bộ đồng hồ Cristian (TIMESYNC), đo RTT (PING/PONG), bù độ trễ
├── discovery.py               # Tìm server trong mạng LAN qua UDP broadcast (DISCOVER -> HERE) + dự phòng IP tay
├── server.py                  # Server asyncio 1 luồng: quản lý phòng, hẹn giờ chốt câu, cắt client đọc chậm, --max-client
├── host_client.py             # Client giao diện tkinter cho Người dẫn (soạn đề, điều khiển, biểu đồ cột Canvas, xuất CSV)
├── player_client.py           # Client giao diện tkinter cho Người chơi (vào PIN, 4 nút màu, đồng hồ theo giờ server, chat)
├── data/                      # Bộ câu hỏi mẫu JSON, ảnh PNG mẫu (dữ liệu mô phỏng), thư mục xuất kết quả CSV
├── tests/                     # Bộ kiểm thử tự động (>= 15 ca) chạy bằng 1 lệnh với --host, --port
├── experiments/               # Script thí nghiệm tải (200 người chơi giả lập, --delay 100 ms, so sánh bù RTT)
└── docs/                      # Đặc tả giao thức (bảng thông điệp, mã lỗi, sơ đồ trạng thái/trình tự), báo cáo PDF
```

### Vì sao nên dựng theo cấu trúc này?
1. **Kế thừa từ Bài tập 4, 6, 7 (không viết lại từ đầu):** Giữ lại lớp đóng khung thông điệp (`protocol.py`), tìm phòng UDP (`discovery.py`), mô hình server `asyncio` của Bài tập 6 và giao diện `tkinter` + `Queue` + `root.after()` của Bài tập 7.
2. **Tách "logic thuần – vỏ vào ra":** `quiz_logic.py` và `chat_logic.py` chỉ nhận lệnh và trả về danh sách `(thông điệp, người nhận)` mà không gọi `send`/`recv`, giúp kiểm thử hàng loạt ca nghiệp vụ cực nhanh không cần mở socket.
3. **Dùng chung một `protocol.py` cho mọi thành phần:** Server, 2 client và bộ test đều đi qua cùng hàm đóng/mở khung (dòng JSON UTF-8 cắt bằng bộ đệm, có giới hạn kích thước; ảnh PNG đi bằng khung nhị phân tiền tố `!I`, không nhồi nhị phân vào dòng văn bản).
4. **Làm "Điểm khó" trước, ghép giao diện sau:** Tách riêng `time_sync.py` để thử nghiệm và kiểm chứng thuật toán Cristian (`TIMESYNC`), đo RTT (`PING/PONG`), tính điểm có/không bù nửa RTT và hẹn giờ chốt câu bằng `asyncio` ngay từ đầu trước khi ghép vào `tkinter`.

---

## 3. Bảng phân công 5 thành viên (phân công theo chiều dọc)

> **Nguyên tắc bắt buộc:** Mỗi thành viên phụ trách trọn ít nhất một chức năng chính từ **Giao thức → Server → Giao diện → Kiểm thử** (không chia kiểu một người chỉ làm UI, một người chỉ làm server).

| STT | Thành viên | Tài khoản GitHub | Chức năng chính phụ trách trọn gói (Giao thức → Server → UI → Test) | Phần phối hợp chung | Trạng thái |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **TV1** | `<Họ tên - MSSV>` | `<@github>` | Khung `protocol.py`, vỏ `server.py` (`asyncio`, `--max-client`, cắt client đọc chậm), quản lý phòng (`HOST`, `JOIN`, PIN 6 số, chống trùng tên, rớt mạng vào lại giữ điểm) + màn hình kết nối & sảnh chờ. | Trưởng nhóm: quản lý Git, ghép nhánh, kiểm tra `README.md`, nộp bài. | `[ ]` Chưa bắt đầu |
| **TV2** | `<Họ tên - MSSV>` | `<@github>` | **Điểm khó thời gian (`time_sync.py`):** `TIMESYNC` (Cristian), `PING/PONG` đo RTT, vòng câu hỏi (`START`, `NEXT`, `QUESTION`, `ANSWER` → `GOT`), chốt câu hẹn giờ `asyncio`, tính điểm có/không bù nửa RTT + màn hình trả lời 4 nút & đồng hồ đếm ngược. | Chủ trì script thí nghiệm 200 bot & `--delay 100 ms`. | `[ ]` Chưa bắt đầu |
| **TV3** | `<Họ tên - MSSV>` | `<@github>` | Quản lý bộ câu hỏi & Ảnh PNG: soạn/lưu/mở JSON (2–4 đáp án, thời gian mỗi câu), truyền ảnh PNG bằng khung `!I`, làm sạch đường dẫn (chặn `../`), hiển thị câu hỏi & ảnh trên cả Host và Player. | Tổng hợp bản đặc tả giao thức & tạo dữ liệu mẫu mô phỏng. | `[ ]` Chưa bắt đầu |
| **TV4** | `<Họ tên - MSSV>` | `<@github>` | Thống kê, BXH & Xuất kết quả: `REVEAL`, `LEADERBOARD`, `END`, vẽ biểu đồ cột số người chọn từng đáp án bằng `Canvas` trên Host, BXH Top 5 sau mỗi câu, Top 3 cuối trò chơi, xuất kết quả CSV an toàn. | Biên tập phần Thiết kế & Cài đặt trong báo cáo PDF. | `[ ]` Chưa bắt đầu |
| **TV5** | `<Họ tên - MSSV>` | `<@github>` | Tìm phòng LAN qua UDP (`discovery.py`: `DISCOVER/HERE` + nhập IP tay) + **Phòng chat kế thừa BT3–7** (chat chung tự khóa khi đang có câu hỏi, chat riêng, danh sách online, thông báo vào–ra) trên cả 2 giao diện. | Chủ trì bộ kiểm thử tự động ≥ 15 ca, `--selftest` & quay video 2 máy. | `[ ]` Chưa bắt đầu |

---

## 4. Checklist công việc tổng thể

### Giai đoạn 1 — Nền tảng & Đặc tả giao thức
- [ ] Chốt mã nhóm `ZZ` (cổng TCP `9000 + ZZ`, UDP `8000 + ZZ`) và cập nhật lại thông tin trong `README.md`.
- [ ] Chép mã nguồn Bài tập 4, 6, 7 làm khung nền và chạy kiểm tra lại các ca test cũ.
- [ ] Hoàn thiện tài liệu đặc tả giao thức trong `docs/`: bảng thông điệp (`HOST`, `JOIN`, `START`, `NEXT`, `ANSWER`, `GOT`, `TIMESYNC`, `PING/PONG`, `QUESTION`, `REVEAL`, `LEADERBOARD`, `END`, lệnh chat, UDP `DISCOVER/HERE`), bảng mã lỗi, sơ đồ trạng thái phòng (`LOBBY → QUESTION → REVEAL → END`), tối thiểu 3 sơ đồ trình tự (luồng chuẩn, luồng lỗi, luồng mất kết nối).

### Giai đoạn 2 — Điểm khó & Lõi Server
- [ ] Thử nghiệm độc lập `time_sync.py`: đồng bộ đồng hồ Cristian (`TIMESYNC`), đo RTT (`PING/PONG`), kiểm chứng tính điểm có/không bù nửa RTT và từ chối câu trả lời sau thời điểm chốt.
- [ ] Cài đặt `protocol.py` (dòng JSON UTF-8 cắt theo bộ đệm + khung `!I` cho dữ liệu nhị phân PNG, giới hạn kích thước).
- [ ] Cài đặt `quiz_logic.py` và `chat_logic.py` (logic thuần, không chạm socket, kèm unit test).
- [ ] Cài đặt `server.py` (`asyncio`, `--host`, `--port`, `--max-client`, ngắt client đọc chậm, dọn phiên đúng 1 lần khi rớt mạng, giữ điểm khi vào lại, `Ctrl+C` báo gọn cho các client) và responder UDP `DISCOVER → HERE`.

### Giai đoạn 3 — Giao diện `tkinter` đa nền tảng
- [ ] Cài đặt `host_client.py` (mạng chạy luồng/`asyncio` riêng, cập nhật UI qua `Queue` + `root.after()`, báo lỗi bằng hộp thoại, đóng cửa sổ gửi `QUIT`, hỗ trợ `--selftest`).
- [ ] Cài đặt `player_client.py` (cùng kiến trúc `Queue` + `root.after()`, tìm server bằng `DISCOVER` hoặc nhập IP tay, đồng hồ đếm ngược theo giờ server, 4 nút màu lớn, khóa chat khi đang có câu hỏi, hỗ trợ `--selftest`).
- [ ] Chạy thử thông suốt 1 Host + nhiều Player trên cùng máy và trên **ít nhất 2 máy thật trong mạng LAN**.

### Giai đoạn 4 — Kiểm thử tự động & Thí nghiệm bắt buộc
- [ ] Hoàn thiện bộ kiểm thử tự động trong `tests/` (chạy bằng 1 lệnh, nhận `--host`, `--port`, mọi lần đọc có timeout, tự in `Đạt / SAI`, tối thiểu 15 ca: luồng chuẩn, lỗi giao thức, dữ liệu hỏng/UTF-8 lỗi, chặn `../`, giả mạo quyền Host, nhiều client cùng lúc, client đóng ngang rồi vào lại giữ điểm, UDP discovery).
- [ ] Chạy **Thí nghiệm 1 (bắt buộc theo đề LTM12):** 200 người chơi giả lập (1 tiến trình `asyncio`) trả lời ngẫu nhiên 10 câu — đo thời gian từ khi Host bấm câu tiếp tới khi người cuối nhận câu hỏi; thêm nhóm trễ `--delay 100` ms và so sánh điểm khi có/không bù độ trễ.
- [ ] Chạy **Thí nghiệm 2 (để đủ ≥ 2 thí nghiệm có số đo):** Đánh giá độ lệch đồng bộ Cristian (`TIMESYNC`) hoặc hiệu năng/tài nguyên server khi tăng số lượng người chơi (`N = 50, 100, 200`), ghi rõ HĐH, số lõi CPU, phiên bản Python, mạng dùng.

### Giai đoạn 5 — Sản phẩm nộp & Bảo vệ
- [ ] Quay và dựng video `NhomZZ_DoAn_video.mp4` (≤ 5 phút, có thuyết minh/chú thích): phiên sử dụng thật ≥ 3 người trên ≥ 2 máy thật, đi đủ chức năng chính + điểm khó + cảnh đóng ngang một client rồi vào lại.
- [ ] Viết báo cáo `NhomZZ_DoAn.pdf` (dạng văn bản, ≤ 25 trang không kể phụ lục): đủ 8 mục theo yêu cầu + phụ lục (bảng phân công, % đóng góp, lịch sử commit Git, khai báo sử dụng AI).
- [ ] Đóng gói `NhomZZ_DoAn_code.zip` (loại bỏ `.venv`, `__pycache__`, tệp dữ liệu thử lớn) và kiểm tra chạy lại đúng từng lệnh trong `README.md` trên thư mục sạch.
- [ ] Ôn tập vấn đáp cá nhân (mỗi thành viên giải thích và sửa được mã phần mình phụ trách; không làm slide).

---

## 5. Khung lệnh chạy (cập nhật chính xác khi có mã nguồn)

> Mọi chương trình đều nhận `--host` và `--port` qua `argparse` (server mặc định `0.0.0.0`, client và bộ kiểm thử mặc định `127.0.0.1`). Thay `<9000+ZZ>` bằng cổng thực tế của nhóm (ví dụ nhóm `12` → `9012`).

```bash
# 1. Chạy server
python server.py --host 0.0.0.0 --port <9000+ZZ> --max-client 300

# 2. Chạy client Người dẫn (Host)
python host_client.py --host 127.0.0.1 --port <9000+ZZ>

# 3. Chạy client Người chơi (Player) - có thể bỏ --host nếu dùng UDP DISCOVER trong LAN
python player_client.py --host 127.0.0.1 --port <9000+ZZ>

# 4. Chạy tự kiểm thử phần mạng không cần giao diện
python host_client.py --selftest --host 127.0.0.1 --port <9000+ZZ>
python player_client.py --selftest --host 127.0.0.1 --port <9000+ZZ>

# 5. Chạy bộ kiểm thử tự động (>= 15 ca)
python tests/run_tests.py --host 127.0.0.1 --port <9000+ZZ>

# 6. Chạy thí nghiệm giả lập 200 người chơi + nhóm trễ 100 ms
python experiments/load_test.py --host 127.0.0.1 --port <9000+ZZ> --players 200 --delay 100
```

### Tài khoản / dữ liệu thử *(bổ sung sau khi tạo dữ liệu mẫu)*
- PIN phòng mẫu: `<cập nhật sau>`
- Bộ câu hỏi mẫu: `data/sample_quiz.json`

---

## 6. Quy ước Git cho nhóm

- Mỗi thành viên dùng **đúng tài khoản GitHub cá nhân** để commit phần việc mình phụ trách (lịch sử commit là một căn cứ đánh giá đóng góp cá nhân).
- Tạo nhánh theo chức năng hoặc thành viên (ví dụ `feat/tv2-timesync`, `feat/tv5-chat-udp`), kiểm thử ổn trước khi gộp vào `main`.
- Không commit các thư mục/tệp sinh tự động hoặc dữ liệu lớn (`.venv/`, `__pycache__/`, `*.pyc`, tệp video, file nén nộp bài).
- Luôn giữ dữ liệu mẫu là **dữ liệu mô phỏng** (không dùng thông tin thật của người khác).
