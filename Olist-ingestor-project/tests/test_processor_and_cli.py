import csv
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from batch_ingestor.__main__ import config_from_args, main, parse_args
from batch_ingestor.config import IngestConfig
from batch_ingestor.processor import ingest_folder


class TestProcessorAndCLI(unittest.TestCase):
    def test_ingest_config_reads_env_vars(self):
        with patch.dict(
            os.environ,
            {
                "INGEST_INPUT_DIR": "custom_in",
                "INGEST_OUTPUT_DIR": "custom_out",
                "INGEST_RECURSIVE": "true",
                "INGEST_STRICT": "1",
            },
            clear=False,
        ):
            cfg = IngestConfig()

        self.assertEqual(cfg.input_dir, Path("custom_in"))
        self.assertEqual(cfg.output_dir, Path("custom_out"))
        self.assertTrue(cfg.recursive)
        self.assertTrue(cfg.strict)

    def test_ingest_folder_handles_mixed_valid_empty_and_malformed_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            in_dir = tmp / "in"
            sub_dir = in_dir / "nested"
            out_dir = tmp / "out"
            sub_dir.mkdir(parents=True)

            (in_dir / "customers.csv").write_text(
                "customer_id,customer_unique_id,customer_zip_code_prefix,customer_city,customer_state\n"
                "c1,u1,12345,sao paulo,SP\n"
                ",u2,12345,rio,RJ\n",
                encoding="utf-8",
            )
            (sub_dir / "payments.json").write_text(
                '{"records": [{"order_id": "o1", "payment_sequential": 1, "payment_type": "boleto", '
                '"payment_installments": 1, "payment_value": 50.0}]}',
                encoding="utf-8",
            )
            (sub_dir / "empty.csv").write_bytes(b"")
            (sub_dir / "broken.json").write_text("{bad json", encoding="utf-8")
            (in_dir / "notes.txt").write_text("ignored", encoding="utf-8")

            cfg = IngestConfig(input_dir=in_dir, output_dir=out_dir, recursive=True)
            report = ingest_folder(cfg)

            self.assertEqual(report["status"], "SUCCESS")
            self.assertEqual(report["summary"]["files_discovered"], 4)
            self.assertEqual(report["summary"]["files_ignored"], 1)
            self.assertEqual(report["summary"]["files_succeeded"], 2)
            self.assertEqual(report["summary"]["files_failed"], 2)
            self.assertEqual(report["summary"]["valid_rows"], 2)
            self.assertEqual(report["summary"]["invalid_rows"], 1)

            report_file = out_dir / "ingestion_report.json"
            self.assertTrue(report_file.exists())
            parsed_report = json.loads(report_file.read_text(encoding="utf-8"))
            self.assertEqual(parsed_report["summary"]["files_failed"], 2)

            with open(out_dir / "customers_valid.csv", encoding="utf-8", newline="") as f:
                self.assertEqual(len(list(csv.DictReader(f))), 1)
            with open(out_dir / "customers_invalid.csv", encoding="utf-8", newline="") as f:
                inv = list(csv.DictReader(f))
                self.assertEqual(len(inv), 1)
                self.assertIn("customer_id is empty", inv[0]["error_reason"])

    def test_fail_fast_aborts_on_first_malformed_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            in_dir = tmp / "in"
            out_dir = tmp / "out"
            in_dir.mkdir()

            (in_dir / "01_broken.json").write_text("{invalid", encoding="utf-8")
            (in_dir / "02_customers.csv").write_text(
                "customer_id,customer_unique_id,customer_zip_code_prefix,customer_city,customer_state\n"
                "c1,u1,12345,sp,SP\n",
                encoding="utf-8",
            )

            cfg = IngestConfig(input_dir=in_dir, output_dir=out_dir, fail_fast=True, dry_run=True)
            report = ingest_folder(cfg)
            self.assertEqual(report["status"], "FAILED")
            self.assertEqual(report["summary"]["files_failed"], 1)
            self.assertEqual(report["summary"]["files_succeeded"], 0)
            self.assertFalse(out_dir.exists())

    def test_cli_parse_args_and_main_execution(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            in_dir = tmp / "in"
            out_dir = tmp / "out"
            in_dir.mkdir()

            (in_dir / "customers.csv").write_text(
                "customer_id,customer_unique_id,customer_zip_code_prefix,customer_city,customer_state\n"
                "c1,u1,12345,sp,SP\n",
                encoding="utf-8",
            )
            (in_dir / "payments.json").write_text(
                '[{"order_id": "o1", "payment_sequential": 1, "payment_type": "boleto", '
                '"payment_installments": 1, "payment_value": 100.0}]',
                encoding="utf-8",
            )

            args = parse_args(
                [
                    "--input-dir",
                    str(in_dir),
                    "--output-dir",
                    str(out_dir),
                    "--tables",
                    "payments",
                    "--formats",
                    "json",
                    "--max-rows",
                    "5",
                    "--dry-run",
                    "--verbose",
                ]
            )
            cfg = config_from_args(args)
            self.assertEqual(cfg.tables, ("payments",))
            self.assertEqual(cfg.formats, ("json",))
            self.assertEqual(cfg.max_rows, 5)
            self.assertTrue(cfg.dry_run)

            code = main(
                [
                    "--input-dir",
                    str(in_dir),
                    "--output-dir",
                    str(out_dir),
                    "--tables",
                    "payments",
                ]
            )
            self.assertEqual(code, 0)
            self.assertTrue((out_dir / "payments_valid.csv").exists())
            self.assertFalse((out_dir / "customers_valid.csv").exists())


if __name__ == "__main__":
    unittest.main()
