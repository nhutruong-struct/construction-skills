"""Compare published JSON downloads with the original CLI bytes, including 1.0 vs 1."""
from hashlib import sha256
import json
import unittest

from servers.catalog import ROOT
from servers.storage import encode


class ReviewDownloads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        html = (ROOT / "index.html").read_text("utf8")
        cls.data = json.loads(html.split('id="catalog">', 1)[1].split("</script>", 1)[0])
        cls.files = cls.data["reviewFiles"]

    def test_every_download_is_the_exact_source_or_result(self):
        data = self.data
        samples = [*data["workbench"], *data["extendedCases"], *data["workbenchVariants"].values()]
        records = [(item["role"] or item["name"], item) for item in samples]
        records.extend((item["code"], item) for item in data["evidenceCases"])
        records.extend((f"standards-{i}", item)
                       for i, item in enumerate(data.get("inbox", {}).get("matrix", [])))
        records.extend((job["code"] + "-" + stage["id"], stage)
                       for job in data.get("assignments", []) for stage in job["stages"])
        self.assertEqual(len(records), len(self.files))
        for key, item in records:
            with self.subTest(key=key):
                for part in ("packet", "result"):
                    self.assertEqual(self.files[key][part].encode("utf8"), encode(item[part]))

    def test_reopen_original_tables_after_text_download(self):
        for key, docs in self.files.items():
            packet = json.loads(docs["packet"])
            header = packet["assets"].get(packet["args"].get("source_id"))
            if not isinstance(header, dict) or not str(header.get("profile", "")).startswith("review-r"):
                continue
            for source in header["sources"].values():
                contents = encode(packet["assets"][source["asset_id"]])
                self.assertEqual(sha256(contents).hexdigest(), source["sha256"], key)

    def test_cli_bytes_include_original_numeric_spelling(self):
        from servers.guide import _review_files
        item = dict(name="decimal", role=None, packet={"x": 1.0}, result={"x": 1.0})
        data = dict(workbench=[item], extendedCases=[], workbenchVariants={}, evidenceCases=[])
        self.assertEqual(_review_files(data)["decimal"]["packet"], '{"x":1.0}')
        data["workbench"].append(item)
        with self.assertRaisesRegex(ValueError, "DUPLICATE_DOWNLOAD"):
            _review_files(data)


if __name__ == "__main__":
    unittest.main()
