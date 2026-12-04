import argparse
import csv
from datetime import datetime
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SCHEMAS = {
    "customers": {"cols": ("customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"), "non_empty": ("customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state")},
    "orders": {"cols": ("order_id", "customer_id", "order_status", "order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date", "order_delivered_customer_date", "order_estimated_delivery_date"), "non_empty": ("order_id", "customer_id", "order_status", "order_purchase_timestamp", "order_estimated_delivery_date"), "dates": ("order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date", "order_delivered_customer_date", "order_estimated_delivery_date")},
    "order_items": {"cols": ("order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_date", "price", "freight_value"), "non_empty": ("order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_date", "price", "freight_value"), "numbers": ("order_item_id", "price", "freight_value"), "dates": ("shipping_limit_date",)},
    "payments": {"cols": ("order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"), "non_empty": ("order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"), "numbers": ("payment_sequential", "payment_installments", "payment_value")},
    "products": {"cols": ("product_id", "product_category_name", "product_name_lenght", "product_description_lenght", "product_photos_qty", "product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"), "non_empty": ("product_id",), "numbers": ("product_name_lenght", "product_description_lenght", "product_photos_qty", "product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm")},
    "exchange_rates": {"cols": ("rate_date", "base_currency", "target_currency", "rate"), "non_empty": ("rate_date", "base_currency", "target_currency", "rate"), "numbers": ("rate",), "short_dates": ("rate_date",)},
}

# 1. Doc tham so CLI
parser = argparse.ArgumentParser(description="Phien ban don gian cua pipeline doc CSV/JSON.")
parser.add_argument("--input-dir", type=Path, default=BASE_DIR / "data")
parser.add_argument("--output-dir", type=Path, default=BASE_DIR / "output" / "simple")
parser.add_argument("-r", "--recursive", action="store_true")
parser.add_argument("--max-rows", type=int, default=None)
parser.add_argument("--dry-run", action="store_true")
args = parser.parse_args()

# 2. Quet thu muc tim file .csv va .json
entries = sorted(args.input_dir.rglob("*") if args.recursive else args.input_dir.iterdir()) 
data_files = [p for p in entries if p.is_file() and p.suffix.lower() in {".csv", ".json"}]  # only csv, json
results_by_table, report = {}, {"files": [], "total_valid": 0, "total_invalid": 0}

# 3. Doc va xu ly tung file (gap file hong thi ghi nhan loi roi di tiep)
for file_path in data_files:
    try:
        if file_path.stat().st_size == 0:
            raise ValueError("File rong 0 byte")
        if file_path.suffix.lower() == ".csv":
            with open(file_path, encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                if not reader.fieldnames:
                    raise ValueError("File CSV thieu header")
                fields = list(reader.fieldnames)
                rows = [r for _, r in zip(range(args.max_rows), reader)] if args.max_rows is not None else list(reader)
        else:
            raw = json.loads(file_path.read_text(encoding="utf-8-sig"))
            rows = raw if isinstance(raw, list) else (raw.get("records") or raw.get("data") or [] if isinstance(raw, dict) else [])
            if not rows or not isinstance(rows[0], dict):
                raise ValueError("File JSON khong co ban ghi hop le")
            rows = rows[:args.max_rows] if args.max_rows is not None else rows
            fields = list(rows[0].keys())

        table_name = next((name for name, s in SCHEMAS.items() if set(s["cols"]).issubset(fields)), None)
        if not table_name:
            raise ValueError("Khong khop schema bang Olist nao")

        # 4. Kiem tra tung dong du lieu va phan vao valid / invalid
        schema = SCHEMAS[table_name]
        bucket = results_by_table.setdefault(table_name, {"valid": [], "invalid": []})
        valid_cnt, invalid_cnt = 0, 0
        for row in rows:
            errors = [f"{c} is empty" for c in schema["non_empty"] if not str(row.get(c) or "").strip()]
            for col in schema.get("numbers", ()):
                val = str(row.get(col) or "").strip()
                if val:
                    try:
                        if float(val) < 0:
                            errors.append(f"{col} < 0")
                    except ValueError:
                        errors.append(f"{col} not a number")
            for col in schema.get("dates", ()):
                val = str(row.get(col) or "").strip()
                if val:
                    try:
                        datetime.strptime(val, "%Y-%m-%d %H:%M:%S")
                    except ValueError:
                        errors.append(f"{col} invalid date")
            for col in schema.get("short_dates", ()):
                val = str(row.get(col) or "").strip()
                if val:
                    try:
                        datetime.strptime(val, "%Y-%m-%d")
                    except ValueError:
                        errors.append(f"{col} invalid date")

            clean = {c: ("" if row.get(c) is None else str(row.get(c)).strip()) for c in schema["cols"]}
            clean["source_file"] = file_path.name
            if not errors:
                bucket["valid"].append(clean)
                valid_cnt += 1
            else:
                clean["error_reason"] = "; ".join(errors)
                bucket["invalid"].append(clean)
                invalid_cnt += 1

        report["total_valid"] += valid_cnt
        report["total_invalid"] += invalid_cnt
        report["files"].append({"file": file_path.name, "table": table_name, "status": "SUCCESS", "valid": valid_cnt, "invalid": invalid_cnt})
    except Exception as exc:
        print(f"[BO QUA FILE LOI] {file_path.name}: {exc}")
        report["files"].append({"file": file_path.name, "status": "FAILED", "error": str(exc)})

# 5. Ghi ket qua CSV va bao cao JSON (tru khi --dry-run)
if not args.dry_run:
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for table_name, bucket in results_by_table.items():
        cols = list(SCHEMAS[table_name]["cols"]) + ["source_file"]
        for kind, extra in [("valid", []), ("invalid", ["error_reason"])]:
            with open(args.output_dir / f"{table_name}_{kind}.csv", "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=cols + extra)
                w.writeheader()
                w.writerows(bucket[kind])
    (args.output_dir / "ingestion_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

print(f"Hoan tat! Hop le: {report['total_valid']} | Loi: {report['total_invalid']} | Tong file quet: {len(data_files)}")
