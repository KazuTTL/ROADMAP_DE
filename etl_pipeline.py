import csv
from datetime import datetime
import json
from pathlib import Path

# Khai báo các đường dẫn
DATA_DIR = Path("raw_data")
OUTPUT_CSV = Path("player_stats.csv")
LOG_FILE = Path("pipeline.log")

def write_log(message: str) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{now}] {message}\n"

    # Mở file với mode 'a' để ghi nối tiếp vào cuối file
    with open(LOG_FILE, mode="a", encoding="utf-8") as f:
        f.write(log_entry)

def extract_match_data(file_path: Path) -> list[dict]:
    # Mode 'r' để đọc file
    with open(file_path, mode="r", encoding="utf-8") as f:
        data = json.load(f)

    match_id = data.get("match_id", "")
    opponent = data.get("opponent", "")
    players = data.get("players", [])

    extracted_rows = []
    for player in players:
        row = {
            "Match_ID": match_id,
            "Opponent": opponent,
            "Player_Name": player.get("name", ""),
            "Goals": player.get("goals", 0),
            "Assists": player.get("assists", 0),
            "Minutes_Played": player.get("minutes", 0),
        }
        extracted_rows.append(row)

    return extracted_rows

def save_to_csv(rows: list[dict], output_path: Path) -> None:
    if not rows:
        return

    fieldnames = [
        "Match_ID",
        "Opponent",
        "Player_Name",
        "Goals",
        "Assists",
        "Minutes_Played",
    ]

    with open(output_path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()  # Ghi dòng tiêu đề cột
        writer.writerows(rows)  # Ghi toàn bộ các dòng dữ liệu
def main():
    write_log("BẮT ĐẦU CHẠY PIPELINE")
    all_player_rows = []

    if not DATA_DIR.exists():
        write_log(f"LỖI: Thư mục {DATA_DIR} không tồn tại.")
        return

    # Quét qua tất cả các file trong thư mục
    for file_path in DATA_DIR.iterdir():
        # Bỏ qua nếu là thư mục con hoặc không phải đuôi .json
        if not file_path.is_file() or file_path.suffix != ".json":
            write_log(f"Bỏ qua file: {file_path.name} (Không đúng định dạng JSON).")
            continue

        try:
            rows = extract_match_data(file_path)
            all_player_rows.extend(rows)
            write_log(
                f"Đang xử lý file: {file_path.name} - Trích xuất thành công {len(rows)} bản ghi."
            )
        except json.JSONDecodeError:
            write_log(f"LỖI: File {file_path.name} bị hỏng, không thể decode JSON.")
        except Exception as e:
            write_log(f"LỖI không xác định khi xử lý {file_path.name}: {str(e)}")

    # Ghi dữ liệu đã tổng hợp ra CSV
    save_to_csv(all_player_rows, OUTPUT_CSV)
    write_log(
        f"KẾT THÚC PIPELINE. Tổng cộng: {len(all_player_rows)} bản ghi đã lưu vào CSV."
    )
    print("Pipeline hoàn tất! Kiểm tra file player_stats.csv và pipeline.log.")


if __name__ == "__main__":
    main()