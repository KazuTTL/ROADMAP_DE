import time
import random
import requests

# 1. Định nghĩa các Exception rõ nghĩa cho hệ thống của bạn
class PartnerAPIError(Exception):
    """Lỗi chung khi gọi API đối tác"""
    pass

class ResourceNotFoundError(PartnerAPIError):
    """Lỗi 404 - Không tìm thấy dữ liệu"""
    pass

class PartnerUnavailableError(PartnerAPIError):
    """Lỗi 5xx - Hệ thống đối tác sập sau nhiều lần thử lại"""
    pass


def call_api_with_resilience(url: str, max_retries: int = 3):
    for attempt in range(1, max_retries + 1):
        try:
            response = requests.get(url, timeout=5)
            status = response.status_code

            # Case 1: Thành công (200 - 299)
            if 200 <= status < 300:
                return response.json()

            # Case 2: Lỗi 404 -> Không retry, báo lỗi nghiệp vụ ngay
            if status == 404:
                raise ResourceNotFoundError(f"Không tìm thấy tài nguyên tại {url}")

            # Case 3: Lỗi 429 (Rate Limit) -> Đọc header Retry-After nếu có
            if status == 429:
                retry_after = int(response.headers.get("Retry-After", 2))
                print(f"[429] Bị giới hạn tốc độ. Chờ {retry_after}s...")
                time.sleep(retry_after)
                continue

            # Case 4: Lỗi 5xx (500, 502, 503, 504) -> Cho phép Retry
            if status >= 500:
                raise requests.exceptions.HTTPError(f"Server Error: {status}")

            # Các lỗi 4xx khác (400, 403...) -> Không retry
            raise PartnerAPIError(f"Lỗi Client không thể phục hồi: {status} - {response.text}")

        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError, requests.exceptions.HTTPError) as e:
            print(f"Lần thử {attempt}/{max_retries} thất bại: {e}")
            
            if attempt == max_retries:
                raise PartnerUnavailableError(f"API đối tác không phản hồi sau {max_retries} lần thử.") from e

            # Tính thời gian chờ Exponential Backoff + Jitter: 2^attempt + ngẫu nhiên (0 -> 1s)
            wait_time = (2 ** attempt) + random.uniform(0, 1)
            print(f"Đang đợi {wait_time:.2f}s trước khi thử lại...")
            time.sleep(wait_time)


# --- CHẠY THỬ NGHIỆM VỚI DUMMYJSON ---
if __name__ == "__main__":
    print("--- Test 1: Gặp lỗi 503 (Sẽ tự động retry 3 lần rồi báo lỗi) ---")
    try:
        call_api_with_resilience("https://dummyjson.com/http/503")
    except PartnerUnavailableError as err:
        print("Kết quả:", err)

    print("\n--- Test 2: Gặp lỗi 404 (Không retry, thoát ngay lập tức) ---")
    try:
        call_api_with_resilience("https://dummyjson.com/http/404")
    except ResourceNotFoundError as err:
        print("Kết quả:", err)