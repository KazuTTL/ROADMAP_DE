import time
import requests

def fetch_all_paginated(resource: str, limit: int = 30) -> list[dict]:
    """
    Lấy toàn bộ dữ liệu từ một endpoint của DummyJSON bằng cơ chế phân trang skip/limit.
    """
    base_url = f"https://dummyjson.com/{resource}"
    all_items = []
    skip = 0

    with requests.Session() as session:
        while True:
            params = {
                "limit": limit,
                "skip": skip
            }
            
            response = session.get(base_url, params=params, timeout=10)
            response.raise_for_status()  # Báo lỗi ngay nếu HTTP status >= 400
            
            data = response.json()
            items = data.get(resource, [])
            total = data.get("total", 0)

            if not items:
                break

            all_items.extend(items)
            skip += len(items)

            print(f"Đã tải {len(all_items)}/{total} bản ghi...")

            # Dừng vòng lặp khi đã lấy đủ tổng số bản ghi
            if skip >= total:
                break

            # Nghỉ nhẹ 0.1s để tránh spam request liên tục
            time.sleep(0.1)

    return all_items

if __name__ == "__main__":
    products = fetch_all_paginated("products", limit=50)
    print(f"\nHoàn tất! Tổng số sản phẩm lấy được: {len(products)}")
    for cnt in range(4):
        print(products[cnt])
    print("Sản phẩm đầu tiên:", products[0]["title"])