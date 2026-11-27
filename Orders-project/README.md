# Order Processor

He thong xu ly va kiem tra tinh hop le cua du lieu don hang (Orders).

## Cau truc thu muc

```
order_project/
├── pyproject.toml
├── README.md
├── .gitignore
├── data/
│   └── orders.csv              # Du lieu dau vao, tach khoi code
├── output/                     # valid_orders.csv, invalid_orders.csv (khong commit)
├── order_processor/
│   ├── __init__.py
│   ├── __main__.py
│   ├── config.py
│   ├── validator.py
│   └── processor.py
└── tests/
    └── test_validator.py
```

## Cai dat va khoi chay

### 1. Khoi chay chuong trinh
Chay truc tiep module tu thu muc goc cua du an:

```bash
python -m order_processor
```

Hoac truyen tham so tuy chon:

```bash
python -m order_processor --input data/orders.csv --valid output/valid_orders.csv --invalid output/invalid_orders.csv
```

### 2. Chay kiem thu (Tests)
Kiem thu don vi su dung bo thu vien unittest tieu chuan hoac pytest:

```bash
python -m unittest tests/test_validator.py
```

Neu co pytest:

```bash
pytest tests/
```

## Quy tac kiem tra hop le (Validation Rules)

1. Cac truong bat buoc (order_id, customer_id, product): khong duoc de trong.
2. Ma don hang (order_id): khong duoc trung lap trong cung mot lan xu ly.
3. So luong (quantity): phai la so nguyen duong (> 0).
4. Don gia (unit_price): phai la so thuc khong am (>= 0).
5. Ngay dat hang (order_date): dung dinh dang YYYY-MM-DD va la ngay hop le trong lich.
6. So luong cot: du lieu khong duoc thua cot so voi header quy dinh.
