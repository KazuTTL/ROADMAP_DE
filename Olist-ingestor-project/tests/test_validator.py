from pathlib import Path
import unittest

from batch_ingestor.config import TABLE_SCHEMAS
from batch_ingestor.validator import infer_table_name, validate_row


class TestSchemaInferenceAndValidator(unittest.TestCase):
    def test_infer_table_name_for_olist_tables(self):
        for name, schema in TABLE_SCHEMAS.items():
            inferred, missing = infer_table_name(Path(f"random_{name}.csv"), schema.required_columns)
            self.assertEqual(inferred, name)
            self.assertEqual(missing, [])

        inferred_partial, missing_cols = infer_table_name(
            Path("orders_broken.csv"),
            ["order_id", "customer_id"],
        )
        self.assertEqual(inferred_partial, "orders")
        self.assertIn("order_status", missing_cols)

        unknown, unknown_missing = infer_table_name(Path("foo.csv"), ["col_a", "col_b"])
        self.assertIsNone(unknown)
        self.assertEqual(unknown_missing, [])

    def test_orders_nullable_timestamps_and_strict_mode(self):
        schema = TABLE_SCHEMAS["orders"]
        row = {
            "order_id": "ord_1",
            "customer_id": "cust_1",
            "order_status": "canceled",
            "order_purchase_timestamp": "2018-08-10 10:15:00",
            "order_approved_at": None,
            "order_delivered_carrier_date": "",
            "order_delivered_customer_date": "",
            "order_estimated_delivery_date": "2018-08-20 00:00:00",
        }
        self.assertEqual(validate_row(row, schema, strict=False), [])
        strict_errors = validate_row(row, schema, strict=True)
        self.assertIn("order_approved_at is empty", strict_errors)
        self.assertIn("order_delivered_customer_date is empty", strict_errors)

    def test_order_items_numeric_and_timestamp_validation(self):
        schema = TABLE_SCHEMAS["order_items"]
        valid_row = {
            "order_id": "ord_1",
            "order_item_id": "1",
            "product_id": "prod_1",
            "seller_id": "sell_1",
            "shipping_limit_date": "2018-08-15 12:00:00",
            "price": "120.50",
            "freight_value": "0.0",
        }
        self.assertEqual(validate_row(valid_row, schema), [])

        bad_row = {
            "order_id": "ord_1",
            "order_item_id": "0",
            "product_id": "prod_1",
            "seller_id": "sell_1",
            "shipping_limit_date": "invalid-date",
            "price": "-5.0",
            "freight_value": "abc",
        }
        errors = validate_row(bad_row, schema, has_extra_columns=True)
        self.assertIn("order_item_id must be > 0", errors)
        self.assertIn("price must be >= 0", errors)
        self.assertIn("freight_value is not a number", errors)
        self.assertTrue(any("shipping_limit_date is invalid" in e for e in errors))
        self.assertIn("row has extra columns", errors)

    def test_payments_and_products_validation(self):
        pay_schema = TABLE_SCHEMAS["payments"]
        bad_pay = {
            "order_id": "o1",
            "payment_sequential": 0,
            "payment_type": "credit_card",
            "payment_installments": -1,
            "payment_value": -10,
        }
        pay_errors = validate_row(bad_pay, pay_schema)
        self.assertIn("payment_sequential must be > 0", pay_errors)
        self.assertIn("payment_installments must be >= 0", pay_errors)
        self.assertIn("payment_value must be >= 0", pay_errors)

        prod_schema = TABLE_SCHEMAS["products"]
        prod_optional_empty = {
            "product_id": "p1",
            "product_category_name": "",
            "product_name_lenght": "",
            "product_description_lenght": "",
            "product_photos_qty": "",
            "product_weight_g": "",
            "product_length_cm": "",
            "product_height_cm": "",
            "product_width_cm": "",
        }
        self.assertEqual(validate_row(prod_optional_empty, prod_schema, strict=False), [])
        self.assertTrue(len(validate_row(prod_optional_empty, prod_schema, strict=True)) >= 8)

    def test_exchange_rates_validation(self):
        schema = TABLE_SCHEMAS["exchange_rates"]
        valid_rate = {
            "rate_date": "2017-05-10",
            "base_currency": "BRL",
            "target_currency": "USD",
            "rate": "0.315",
        }
        self.assertEqual(validate_row(valid_rate, schema), [])

        bad_rate = {
            "rate_date": "2017/05/10",
            "base_currency": "",
            "target_currency": "USD",
            "rate": "0",
        }
        errors = validate_row(bad_rate, schema)
        self.assertIn("base_currency is empty", errors)
        self.assertIn("rate must be > 0", errors)
        self.assertTrue(any("rate_date is invalid" in e for e in errors))

        nan_rate = {
            "rate_date": "2017-05-10",
            "base_currency": "BRL",
            "target_currency": "USD",
            "rate": "nan",
        }
        self.assertIn("rate is not a number", validate_row(nan_rate, schema))


if __name__ == "__main__":
    unittest.main()
