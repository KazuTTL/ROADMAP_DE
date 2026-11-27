from datetime import datetime
from typing import Set

from .config import DATE_FORMAT, DEFAULT_MIN_PRICE, DEFAULT_MIN_QUANTITY


def validate_row(
    row: dict,
    seen_order_ids: Set[str],
    date_format: str = DATE_FORMAT,
    min_quantity: int = DEFAULT_MIN_QUANTITY,
    min_price: float = DEFAULT_MIN_PRICE,
    allow_duplicates: bool = False,
    has_extra_columns: bool = False,
) -> list[str]:
    """Kiem tra mot dong du lieu don hang va tra ve danh sach loi neu co.

    Args:
        row: Du lieu mot dong tu DictReader.
        seen_order_ids: Tap hop cac ma order_id da xuat hien truoc do.
        date_format: Dinh dang ngay yeu cau (mac dinh: %Y-%m-%d).
        min_quantity: So luong toi thieu hop le (mac dinh: 1).
        min_price: Don gia toi thieu hop le (mac dinh: 0.0).
        allow_duplicates: Co cho phep trung lap order_id hay khong.
        has_extra_columns: Co bao dong bi thua cot so voi header hay khong.

    Returns:
        Danh sach chuoi mo ta cac loi tim thay tren dong.
    """
    errors: list[str] = []

    # 1. Kiem tra cac truong bat buoc khong duoc de trong
    order_id = (row.get("order_id") or "").strip()
    customer_id = (row.get("customer_id") or "").strip()
    product = (row.get("product") or "").strip()

    if not order_id:
        errors.append("order_id is empty")
    if not customer_id:
        errors.append("customer_id is empty")
    if not product:
        errors.append("product is empty")

    # 2. Kiem tra trung lap order_id (bo qua neu allow_duplicates=True)
    if order_id and not allow_duplicates:
        if order_id in seen_order_ids:
            errors.append(f"duplicate order_id ({order_id})")
        else:
            seen_order_ids.add(order_id)

    # 3. Kiem tra quantity: phai la so nguyen va >= min_quantity
    qty_raw = (row.get("quantity") or "").strip()
    try:
        qty = int(qty_raw)
        if qty < min_quantity:
            if min_quantity == 1:
                errors.append("quantity must be greater than 0")
            else:
                errors.append(f"quantity must be >= {min_quantity}")
    except ValueError:
        errors.append("quantity is not an integer")

    # 4. Kiem tra unit_price: phai la so thuc va >= min_price
    price_raw = (row.get("unit_price") or "").strip()
    try:
        price = float(price_raw)
        if price < min_price:
            errors.append(f"unit_price must be >= {min_price:g}")
    except ValueError:
        errors.append("unit_price is not a number")

    # 5. Kiem tra order_date: dung dinh dang va ngay hop le
    date_raw = (row.get("order_date") or "").strip()
    try:
        datetime.strptime(date_raw, date_format)
    except ValueError:
        errors.append(f"order_date is invalid (expected {date_format})")

    # 6. Kiem tra thua cot
    if has_extra_columns:
        errors.append("row has extra columns")

    return errors
