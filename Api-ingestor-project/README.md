# Api-ingestor-project

Dự án thực hành **Phase 6 — APIs with requests** trong Data Engineering Learning Roadmap, sử dụng nguồn dữ liệu công khai **DummyJSON** (`https://dummyjson.com`).

## Mục tiêu học tập
- Hiểu cách gửi HTTP `GET` request bằng thư viện `requests` với `params`, `headers`, và `timeout`.
- Kiểm tra HTTP status codes và xử lý an toàn các phản hồi khác `200` (`4xx`, `5xx`) hoặc lỗi mạng/timeout mà không làm sập chương trình.
- Thực hành kéo dữ liệu có phân trang (**pagination** theo `limit` và `skip`).
- Lưu dữ liệu JSON thô (raw responses) theo từng trang và tệp tổng hợp ra đĩa bằng `pathlib` và `json`.

## Cấu trúc hiện tại (Giai đoạn 1: Script đơn giản)
```text
Api-ingestor-project/
├── .gitignore
├── README.md
├── simple_api_fetch.py    # Script kéo dữ liệu phân trang từ DummyJSON API
├── fetch_frankfurter.py   # Script kéo tỷ giá lịch sử BRL -> USD từ Frankfurter API
├── DummyJson/
│   └── non200.py          # Thử nghiệm retry/backoff và xử lý các HTTP status code
└── output/
    ├── .gitkeep
    ├── pages/             # Lưu raw JSON từng trang từ DummyJSON
    ├── *_raw.json         # Dữ liệu DummyJSON tổng hợp kèm metadata
    └── frankfurter/       # Raw JSON theo năm + bảng tỷ giá phẳng JSON/CSV cho Olist
```

## Cách chạy (từ thư mục `Api-ingestor-project`)

```powershell
# 1. Kéo toàn bộ sản phẩm từ DummyJSON (30 sản phẩm/trang)
..\venv\Scripts\python.exe simple_api_fetch.py

# 2. Chạy thử nhanh 2 trang đầu (mỗi trang 10 bản ghi) và test xử lý lỗi 404 (non-200)
..\venv\Scripts\python.exe simple_api_fetch.py --limit 10 --max-pages 2 --test-non-200

# 3. Kéo thử tài nguyên khác của DummyJSON (ví dụ users hoặc carts)
..\venv\Scripts\python.exe simple_api_fetch.py --resource users --limit 20

# 4. Kéo tỷ giá lịch sử BRL -> USD (2016-09-01 đến 2018-10-31) phục vụ Olist
..\venv\Scripts\python.exe fetch_frankfurter.py
```

## Bước tiếp theo
Sau khi đọc hiểu và chạy thành thạo `simple_api_fetch.py`, bước tiếp theo sẽ là:
1. Tách cấu trúc thành package có tổ chức (`config`, `client`, `storage`, `cli`).
2. Bổ sung retry/logging và viết unit tests (mock HTTP responses bằng `unittest.mock`).
3. Kết hợp kéo thêm API tỷ giá/ngày lễ cho bộ dữ liệu Olist để chuyển sang **Pandas for ETL**.
