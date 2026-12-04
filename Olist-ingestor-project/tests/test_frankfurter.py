import csv
from datetime import date
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import requests

from batch_ingestor.__main__ import config_from_args, parse_args
from batch_ingestor.config import IngestConfig
from batch_ingestor.frankfurter import (
    FrankfurterAPIError,
    fetch_exchange_rates,
    split_date_range_by_year,
)
from batch_ingestor.processor import ingest_folder


def _mock_response(status_code: int, payload: object = None, text: str = "") -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = text or (json.dumps(payload) if payload is not None else "")
    if payload is not None:
        resp.json.return_value = payload
    else:
        resp.json.side_effect = ValueError("No JSON")
    return resp


class TestFrankfurterIntegration(unittest.TestCase):
    def test_split_date_range_by_year(self):
        chunks = split_date_range_by_year(date(2016, 9, 1), date(2018, 10, 31))
        self.assertEqual(
            chunks,
            [
                (date(2016, 9, 1), date(2016, 12, 31)),
                (date(2017, 1, 1), date(2017, 12, 31)),
                (date(2018, 1, 1), date(2018, 10, 31)),
            ],
        )

    def test_fetch_exchange_rates_merges_and_deduplicates_boundary_dates(self):
        payload_2016 = {
            "amount": 1.0,
            "base": "BRL",
            "rates": {
                "2016-12-29": {"USD": 0.307},
                "2016-12-30": {"USD": 0.308},
            },
        }
        payload_2017 = {
            "amount": 1.0,
            "base": "BRL",
            "rates": {
                "2016-12-30": {"USD": 0.308},
                "2017-01-02": {"USD": 0.305},
            },
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            in_dir = tmp / "data"
            raw_dir = tmp / "raw_api"

            with patch(
                "batch_ingestor.frankfurter.requests.get",
                side_effect=[
                    _mock_response(200, payload_2016),
                    _mock_response(200, payload_2017),
                ],
            ) as mock_get:
                result = fetch_exchange_rates(
                    base_currency="brl",
                    target_currency="usd",
                    start_date="2016-12-29",
                    end_date="2017-01-02",
                    input_dir=in_dir,
                    raw_api_dir=raw_dir,
                )

            self.assertEqual(mock_get.call_count, 2)
            self.assertEqual(result["status"], "SUCCESS")
            self.assertEqual(result["chunks_fetched"], 2)
            self.assertEqual(result["total_records"], 3)
            self.assertTrue((raw_dir / "rates_BRL_USD_2016.json").exists())
            self.assertTrue((raw_dir / "rates_BRL_USD_2017.json").exists())

            dataset_path = in_dir / "olist_exchange_rates_brl_usd.json"
            self.assertTrue(dataset_path.exists())
            saved = json.loads(dataset_path.read_text(encoding="utf-8"))
            self.assertEqual(
                [r["rate_date"] for r in saved["records"]],
                ["2016-12-29", "2016-12-30", "2017-01-02"],
            )

    def test_fetch_exchange_rates_raises_on_errors_and_bad_inputs(self):
        with self.assertRaises(FrankfurterAPIError) as ctx_cur:
            fetch_exchange_rates(base_currency="BRL", target_currency="BRL")
        self.assertEqual(ctx_cur.exception.code, "invalid_currency")

        with self.assertRaises(FrankfurterAPIError) as ctx_dt:
            fetch_exchange_rates(start_date="2018-01-01", end_date="2017-01-01")
        self.assertEqual(ctx_dt.exception.code, "invalid_date_range")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            with patch(
                "batch_ingestor.frankfurter.requests.get",
                return_value=_mock_response(404, text="Not Found"),
            ):
                with self.assertRaises(FrankfurterAPIError) as ctx_http:
                    fetch_exchange_rates(
                        start_date="2017-01-01",
                        end_date="2017-01-05",
                        input_dir=tmp / "in",
                        raw_api_dir=tmp / "raw",
                    )
                self.assertEqual(ctx_http.exception.code, "http_404")

            with patch(
                "batch_ingestor.frankfurter.requests.get",
                side_effect=requests.exceptions.Timeout("timed out"),
            ):
                with self.assertRaises(FrankfurterAPIError) as ctx_to:
                    fetch_exchange_rates(
                        start_date="2017-01-01",
                        end_date="2017-01-05",
                        input_dir=tmp / "in",
                        raw_api_dir=tmp / "raw",
                    )
                self.assertEqual(ctx_to.exception.code, "timeout")

    def test_ingest_folder_with_fetch_rates_and_cli_parsing(self):
        args = parse_args(
            [
                "--fetch-rates",
                "--rate-base",
                "brl",
                "--rate-target",
                "eur",
                "--rate-start-date",
                "2017-01-01",
                "--rate-end-date",
                "2017-01-05",
                "--api-timeout",
                "5",
            ]
        )
        parsed_cfg = config_from_args(args)
        self.assertTrue(parsed_cfg.fetch_rates)
        self.assertEqual(parsed_cfg.rate_base, "BRL")
        self.assertEqual(parsed_cfg.rate_target, "EUR")
        self.assertEqual(parsed_cfg.api_timeout, 5.0)

        payload_2017 = {
            "amount": 1.0,
            "base": "BRL",
            "rates": {
                "2017-01-02": {"USD": 0.305},
                "2017-01-03": {"USD": 0.306},
            },
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            in_dir = tmp / "in"
            out_dir = tmp / "out"
            raw_dir = tmp / "raw"

            with patch(
                "batch_ingestor.frankfurter.requests.get",
                return_value=_mock_response(200, payload_2017),
            ):
                cfg = IngestConfig(
                    input_dir=in_dir,
                    output_dir=out_dir,
                    raw_api_dir=raw_dir,
                    fetch_rates=True,
                    rate_start_date="2017-01-01",
                    rate_end_date="2017-01-05",
                )
                report = ingest_folder(cfg)

            self.assertEqual(report["status"], "SUCCESS")
            self.assertEqual(report["api_ingestion"]["status"], "SUCCESS")
            self.assertEqual(report["summary"]["valid_rows"], 2)

            with open(out_dir / "exchange_rates_valid.csv", encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["rate_date"], "2017-01-02")

    def test_ingest_folder_handles_api_failure(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            in_dir = tmp / "in"
            out_dir = tmp / "out"
            raw_dir = tmp / "raw"
            in_dir.mkdir()

            (in_dir / "customers.csv").write_text(
                "customer_id,customer_unique_id,customer_zip_code_prefix,customer_city,customer_state\n"
                "c1,u1,12345,sp,SP\n",
                encoding="utf-8",
            )

            with patch(
                "batch_ingestor.frankfurter.requests.get",
                return_value=_mock_response(500, text="Server Error"),
            ):
                cfg = IngestConfig(
                    input_dir=in_dir,
                    output_dir=out_dir,
                    raw_api_dir=raw_dir,
                    fetch_rates=True,
                    rate_start_date="2017-01-01",
                    rate_end_date="2017-01-05",
                    fail_fast=False,
                )
                report = ingest_folder(cfg)

            self.assertEqual(report["status"], "FAILED")
            self.assertEqual(report["api_ingestion"]["error_code"], "http_500")
            self.assertEqual(report["summary"]["valid_rows"], 1)

            with patch(
                "batch_ingestor.frankfurter.requests.get",
                return_value=_mock_response(500, text="Server Error"),
            ):
                cfg_fast = IngestConfig(
                    input_dir=in_dir,
                    output_dir=out_dir,
                    raw_api_dir=raw_dir,
                    fetch_rates=True,
                    rate_start_date="2017-01-01",
                    rate_end_date="2017-01-05",
                    fail_fast=True,
                )
                report_fast = ingest_folder(cfg_fast)

            self.assertEqual(report_fast["status"], "FAILED")
            self.assertEqual(report_fast["summary"]["files_discovered"], 0)


if __name__ == "__main__":
    unittest.main()
