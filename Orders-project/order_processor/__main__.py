import argparse
import sys
from pathlib import Path

from .config import DEFAULT_INPUT_FILE, DEFAULT_INVALID_FILE, DEFAULT_VALID_FILE
from .processor import process_orders


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Xu ly va kiem tra tinh hop le cua du lieu Orders CSV."
    )
    parser.add_argument(
        "-i",
        "--input",
        type=Path,
        default=DEFAULT_INPUT_FILE,
        help=f"Duong dan file CSV dau vao (mac dinh: {DEFAULT_INPUT_FILE})",
    )
    parser.add_argument(
        "--valid",
        type=Path,
        default=DEFAULT_VALID_FILE,
        help=f"Duong dan file CSV ket qua hop le (mac dinh: {DEFAULT_VALID_FILE})",
    )
    parser.add_argument(
        "--invalid",
        type=Path,
        default=DEFAULT_INVALID_FILE,
        help=f"Duong dan file CSV ket qua loi (mac dinh: {DEFAULT_INVALID_FILE})",
    )

    args = parser.parse_args()

    result = process_orders(
        input_path=args.input,
        valid_path=args.valid,
        invalid_path=args.invalid,
    )

    if result.get("status") != "SUCCESS":
        sys.exit(1)


if __name__ == "__main__":
    main()
