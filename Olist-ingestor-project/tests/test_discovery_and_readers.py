from pathlib import Path
import tempfile
import unittest

from batch_ingestor.discovery import discover_files
from batch_ingestor.readers import FileReadError, read_records


class TestDiscovery(unittest.TestCase):
    def test_discover_files_flat_and_recursive(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            sub = root / "nested"
            sub.mkdir()

            (root / "a.csv").write_text("x\n1\n", encoding="utf-8")
            (root / "notes.txt").write_text("ignore me", encoding="utf-8")
            (sub / "b.json").write_text('[{"x": 1}]', encoding="utf-8")
            (sub / "readme.md").write_text("# doc", encoding="utf-8")

            flat = discover_files(root, recursive=False)
            self.assertEqual([p.name for p in flat.matched_files], ["a.csv"])
            self.assertEqual([p.name for p in flat.ignored_files], ["notes.txt"])

            rec = discover_files(root, recursive=True)
            self.assertEqual([p.name for p in rec.matched_files], ["a.csv", "b.json"])
            self.assertEqual([p.name for p in rec.ignored_files], ["readme.md", "notes.txt"])

    def test_discover_files_missing_directory(self):
        with self.assertRaises(FileNotFoundError):
            discover_files(Path("non_existent_folder_xyz"))


class TestReaders(unittest.TestCase):
    def test_read_csv_with_max_rows(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            csv_path = Path(tmpdir) / "sample.csv"
            csv_path.write_text("id,val\n1,a\n2,b\n3,c\n", encoding="utf-8-sig")

            fields, rows = read_records(csv_path, max_rows=2)
            self.assertEqual(fields, ["id", "val"])
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[1]["val"], "b")

    def test_read_json_list_and_wrapped_dict(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            list_json = tmp / "list.json"
            list_json.write_text('[{"a": 1, "b": 2}, {"a": 3}]', encoding="utf-8")
            fields, rows = read_records(list_json)
            self.assertEqual(fields, ["a", "b"])
            self.assertEqual(len(rows), 2)

            wrapped_json = tmp / "wrapped.json"
            wrapped_json.write_text('{"records": [{"k": "v1"}, {"k": "v2"}]}', encoding="utf-8")
            w_fields, w_rows = read_records(wrapped_json, max_rows=1)
            self.assertEqual(w_fields, ["k"])
            self.assertEqual(len(w_rows), 1)

    def test_empty_and_malformed_files_raise_file_read_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)

            empty_csv = tmp / "empty.csv"
            empty_csv.write_bytes(b"")
            with self.assertRaises(FileReadError) as ctx1:
                read_records(empty_csv)
            self.assertEqual(ctx1.exception.code, "empty_file")

            ws_json = tmp / "ws.json"
            ws_json.write_text("   \n ", encoding="utf-8")
            with self.assertRaises(FileReadError) as ctx2:
                read_records(ws_json)
            self.assertEqual(ctx2.exception.code, "empty_file")

            bad_json = tmp / "broken.json"
            bad_json.write_text('{"a": [1, 2', encoding="utf-8")
            with self.assertRaises(FileReadError) as ctx3:
                read_records(bad_json)
            self.assertEqual(ctx3.exception.code, "malformed_json")

            bad_utf8 = tmp / "bad_enc.csv"
            bad_utf8.write_bytes(b"\xff\xfe\xfa\xfb")
            with self.assertRaises(FileReadError) as ctx4:
                read_records(bad_utf8)
            self.assertEqual(ctx4.exception.code, "unicode_decode_error")


if __name__ == "__main__":
    unittest.main()
