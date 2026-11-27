import unittest
from order_processor.validator import validate_row


class TestOrderValidator(unittest.TestCase):
    def setUp(self):
        self.seen_order_ids = set()

    def test_valid_row(self):
        row = {
            "order_id": "1001",
            "customer_id": "C001",
            "product": "Laptop",
            "quantity": "2",
            "unit_price": "1200.50",
            "order_date": "2026-01-05",
        }
        errors = validate_row(row, self.seen_order_ids)
        self.assertEqual(errors, [])
        self.assertIn("1001", self.seen_order_ids)

    def test_empty_fields(self):
        row = {
            "order_id": "",
            "customer_id": "   ",
            "product": "",
            "quantity": "1",
            "unit_price": "50.00",
            "order_date": "2026-01-05",
        }
        errors = validate_row(row, self.seen_order_ids)
        self.assertIn("order_id is empty", errors)
        self.assertIn("customer_id is empty", errors)
        self.assertIn("product is empty", errors)

    def test_duplicate_order_id(self):
        self.seen_order_ids.add("1002")
        row = {
            "order_id": "1002",
            "customer_id": "C002",
            "product": "Mouse",
            "quantity": "1",
            "unit_price": "25.00",
            "order_date": "2026-01-06",
        }
        errors = validate_row(row, self.seen_order_ids)
        self.assertIn("duplicate order_id (1002)", errors)

    def test_allow_duplicates_enabled(self):
        self.seen_order_ids.add("1002")
        row = {
            "order_id": "1002",
            "customer_id": "C002",
            "product": "Mouse",
            "quantity": "1",
            "unit_price": "25.00",
            "order_date": "2026-01-06",
        }
        errors = validate_row(row, self.seen_order_ids, allow_duplicates=True)
        self.assertEqual(errors, [])

    def test_invalid_quantity(self):
        # Quantity string khong phai so nguyen
        row_str = {
            "order_id": "1003",
            "customer_id": "C003",
            "product": "Keyboard",
            "quantity": "abc",
            "unit_price": "45.00",
            "order_date": "2026-01-06",
        }
        errors_str = validate_row(row_str, self.seen_order_ids)
        self.assertIn("quantity is not an integer", errors_str)

        # Quantity <= 0
        row_negative = {
            "order_id": "1004",
            "customer_id": "C004",
            "product": "Webcam",
            "quantity": "-3",
            "unit_price": "60.00",
            "order_date": "2026-01-08",
        }
        errors_neg = validate_row(row_negative, self.seen_order_ids)
        self.assertIn("quantity must be greater than 0", errors_neg)

        row_zero = {
            "order_id": "1005",
            "customer_id": "C005",
            "product": "Webcam",
            "quantity": "0",
            "unit_price": "60.00",
            "order_date": "2026-01-08",
        }
        errors_zero = validate_row(row_zero, self.seen_order_ids)
        self.assertIn("quantity must be greater than 0", errors_zero)

    def test_custom_min_quantity(self):
        row = {
            "order_id": "1011",
            "customer_id": "C011",
            "product": "Cable",
            "quantity": "2",
            "unit_price": "10.00",
            "order_date": "2026-01-10",
        }
        errors_fail = validate_row(row, self.seen_order_ids, min_quantity=3)
        self.assertIn("quantity must be >= 3", errors_fail)

        errors_pass = validate_row(row, set(), min_quantity=2)
        self.assertEqual(errors_pass, [])

    def test_invalid_unit_price(self):
        # Gia khong phai so
        row_str = {
            "order_id": "1006",
            "customer_id": "C006",
            "product": "Headset",
            "quantity": "2",
            "unit_price": "invalid",
            "order_date": "2026-01-08",
        }
        errors_str = validate_row(row_str, self.seen_order_ids)
        self.assertIn("unit_price is not a number", errors_str)

        # Gia am
        row_neg = {
            "order_id": "1007",
            "customer_id": "C007",
            "product": "Headset",
            "quantity": "2",
            "unit_price": "-10.5",
            "order_date": "2026-01-08",
        }
        errors_neg = validate_row(row_neg, self.seen_order_ids)
        self.assertIn("unit_price must be >= 0", errors_neg)

        # Gia bang 0 (hop le vi >= 0)
        row_zero = {
            "order_id": "1008",
            "customer_id": "C008",
            "product": "Promo Item",
            "quantity": "1",
            "unit_price": "0",
            "order_date": "2026-01-08",
        }
        errors_zero = validate_row(row_zero, self.seen_order_ids)
        self.assertEqual(errors_zero, [])

    def test_custom_min_price(self):
        row = {
            "order_id": "1012",
            "customer_id": "C012",
            "product": "Mousepad",
            "quantity": "1",
            "unit_price": "5.00",
            "order_date": "2026-01-10",
        }
        errors_fail = validate_row(row, self.seen_order_ids, min_price=10.0)
        self.assertIn("unit_price must be >= 10", errors_fail)

        errors_pass = validate_row(row, set(), min_price=5.0)
        self.assertEqual(errors_pass, [])

    def test_invalid_order_date(self):
        # Sai format hoac ngay khong co that
        row_date = {
            "order_id": "1009",
            "customer_id": "C009",
            "product": "Dock",
            "quantity": "1",
            "unit_price": "150.00",
            "order_date": "2026-13-45",
        }
        errors_date = validate_row(row_date, self.seen_order_ids)
        self.assertTrue(any("order_date is invalid" in e for e in errors_date))

    def test_custom_date_format(self):
        row_vn = {
            "order_id": "1013",
            "customer_id": "C013",
            "product": "Laptop",
            "quantity": "1",
            "unit_price": "1200.00",
            "order_date": "15/03/2026",
        }
        errors_pass = validate_row(row_vn, set(), date_format="%d/%m/%Y")
        self.assertEqual(errors_pass, [])

        errors_fail = validate_row(row_vn, set(), date_format="%Y-%m-%d")
        self.assertTrue(any("order_date is invalid" in e for e in errors_fail))

    def test_extra_columns(self):
        row = {
            "order_id": "1010",
            "customer_id": "C010",
            "product": "Cable",
            "quantity": "5",
            "unit_price": "5.00",
            "order_date": "2026-01-10",
        }
        errors = validate_row(row, self.seen_order_ids, has_extra_columns=True)
        self.assertIn("row has extra columns", errors)


if __name__ == "__main__":
    unittest.main()
