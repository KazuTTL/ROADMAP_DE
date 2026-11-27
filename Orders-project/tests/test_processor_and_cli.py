import csv
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from order_processor.__main__ import config_from_args, main, parse_args
from order_processor.config import ProcessingConfig
from order_processor.processor import process_orders


class TestConfigAndProcessor(unittest.TestCase):
    def test_processing_config_reads_env_vars(self):
        env_overrides = {
            "ORDER_DATE_FORMAT": "%d/%m/%Y",
            "ORDER_MIN_QUANTITY": "3",
            "ORDER_MIN_PRICE": "15.5",
            "ORDER_ALLOW_DUPLICATES": "true",
        }
        with patch.dict(os.environ, env_overrides, clear=False):
            cfg = ProcessingConfig()

        self.assertEqual(cfg.date_format, "%d/%m/%Y")
        self.assertEqual(cfg.min_quantity, 3)
        self.assertEqual(cfg.min_price, 15.5)
        self.assertTrue(cfg.allow_duplicates)

    def test_process_orders_writes_outputs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            input_csv = tmp / "input.csv"
            valid_csv = tmp / "out" / "valid.csv"
            invalid_csv = tmp / "out" / "invalid.csv"

            input_csv.write_text(
                "order_id,customer_id,product,quantity,unit_price,order_date\n"
                "101,C1,Laptop,2,1000,15/03/2026\n"
                "101,C2,Mouse,1,20,16/03/2026\n"
                "103,C3,Keyboard,1,50,31/02/2026\n",
                encoding="utf-8",
            )

            cfg = ProcessingConfig(
                input_path=input_csv,
                valid_path=valid_csv,
                invalid_path=invalid_csv,
                date_format="%d/%m/%Y",
                min_quantity=1,
            )
            result = process_orders(config=cfg)

            self.assertEqual(result["status"], "SUCCESS")
            self.assertEqual(result["total_rows"], 3)
            self.assertEqual(result["valid_count"], 1)
            self.assertEqual(result["invalid_count"], 2)
            self.assertTrue(valid_csv.exists())
            self.assertTrue(invalid_csv.exists())

            with open(invalid_csv, encoding="utf-8", newline="") as f:
                invalid_rows = list(csv.DictReader(f))
            self.assertEqual(len(invalid_rows), 2)
            self.assertIn("duplicate order_id", invalid_rows[0]["error_reason"])
            self.assertIn("order_date is invalid", invalid_rows[1]["error_reason"])

    def test_process_orders_dry_run_skips_file_creation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            input_csv = tmp / "input.csv"
            valid_csv = tmp / "out" / "valid.csv"
            invalid_csv = tmp / "out" / "invalid.csv"

            input_csv.write_text(
                "order_id,customer_id,product,quantity,unit_price,order_date\n"
                "101,C1,Laptop,2,1000,2026-03-15\n"
                "102,C2,Mouse,0,20,2026-03-16\n",
                encoding="utf-8",
            )

            cfg = ProcessingConfig(
                input_path=input_csv,
                valid_path=valid_csv,
                invalid_path=invalid_csv,
                dry_run=True,
            )
            result = process_orders(config=cfg)

            self.assertEqual(result["status"], "SUCCESS")
            self.assertTrue(result["dry_run"])
            self.assertEqual(result["valid_count"], 1)
            self.assertEqual(result["invalid_count"], 1)
            self.assertFalse(valid_csv.exists())
            self.assertFalse(invalid_csv.exists())
            self.assertFalse((tmp / "out").exists())

    def test_process_orders_missing_file_returns_failed(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            result = process_orders(
                input_path=tmp / "nonexistent.csv",
                valid_path=tmp / "valid.csv",
                invalid_path=tmp / "invalid.csv",
            )
            self.assertEqual(result["status"], "FAILED")
            self.assertEqual(result["error"], "file_not_found")


class TestCLI(unittest.TestCase):
    def test_parse_args_and_config_mapping(self):
        args = parse_args(
            [
                "--input",
                "custom.csv",
                "--valid",
                "v.csv",
                "--invalid",
                "i.csv",
                "--date-format",
                "%d/%m/%Y",
                "--min-quantity",
                "5",
                "--min-price",
                "12.5",
                "--allow-duplicates",
                "--dry-run",
                "--verbose",
            ]
        )
        cfg = config_from_args(args)

        self.assertEqual(cfg.input_path, Path("custom.csv"))
        self.assertEqual(cfg.valid_path, Path("v.csv"))
        self.assertEqual(cfg.invalid_path, Path("i.csv"))
        self.assertEqual(cfg.date_format, "%d/%m/%Y")
        self.assertEqual(cfg.min_quantity, 5)
        self.assertEqual(cfg.min_price, 12.5)
        self.assertTrue(cfg.allow_duplicates)
        self.assertTrue(cfg.dry_run)
        self.assertTrue(args.verbose)

    def test_main_runs_with_different_parameters(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            input_csv = tmp / "orders_custom.csv"
            valid_csv = tmp / "valid.csv"
            invalid_csv = tmp / "invalid.csv"

            input_csv.write_text(
                "order_id,customer_id,product,quantity,unit_price,order_date\n"
                "501,C1,Monitor,2,300,15/03/2026\n"
                "501,C2,Monitor,2,300,16/03/2026\n"
                "502,C3,Cable,1,5,17/03/2026\n",
                encoding="utf-8",
            )

            exit_code = main(
                [
                    "--input",
                    str(input_csv),
                    "--valid",
                    str(valid_csv),
                    "--invalid",
                    str(invalid_csv),
                    "--date-format",
                    "%d/%m/%Y",
                    "--min-quantity",
                    "2",
                    "--min-price",
                    "10",
                    "--allow-duplicates",
                ]
            )
            self.assertEqual(exit_code, 0)

            with open(valid_csv, encoding="utf-8", newline="") as f:
                valid_rows = list(csv.DictReader(f))
            with open(invalid_csv, encoding="utf-8", newline="") as f:
                invalid_rows = list(csv.DictReader(f))

            # 501 duoc phep trung lap va co qty=2, price=300 -> ca 2 dong 501 hop le
            self.assertEqual(len(valid_rows), 2)
            # 502 vi pham ca min_quantity (1 < 2) va min_price (5 < 10)
            self.assertEqual(len(invalid_rows), 1)
            self.assertIn("quantity must be >= 2", invalid_rows[0]["error_reason"])
            self.assertIn("unit_price must be >= 10", invalid_rows[0]["error_reason"])

    def test_main_returns_nonzero_on_missing_file(self):
        exit_code = main(["--input", "does_not_exist.csv", "--dry-run"])
        self.assertEqual(exit_code, 1)


if __name__ == "__main__":
    unittest.main()
