import os
import tempfile
import unittest
from pathlib import Path
from typing import get_type_hints


from tools.market_research_exporter.tool import ExportResult, ResearchRecord, export_report


VALID_RECORDS = [
    {
        "competitor": "Cursor",
        "dimension": "positioning",
        "claim": "AI-first code editor.",
        "source_url": "https://cursor.com",
        "confidence": "high",
    }
]


class MarketResearchExporterTest(unittest.TestCase):
    def test_export_report_writes_markdown_and_json(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            old_cwd = os.getcwd()
            try:
                os.chdir(tmpdir)
                result = export_report(VALID_RECORDS, basename="example")
            finally:
                os.chdir(old_cwd)

            self.assertTrue(result["ok"])
            self.assertTrue(Path(tmpdir, result["markdown_path"]).exists())
            self.assertTrue(Path(tmpdir, result["json_path"]).exists())

    def test_export_report_rejects_non_workspace_output(self):
        with self.assertRaisesRegex(ValueError, "workspace/output"):
            export_report(VALID_RECORDS, output_dir="/tmp/out")

    def test_export_report_rejects_output_traversal(self):
        with self.assertRaisesRegex(ValueError, "relative path"):
            export_report(VALID_RECORDS, output_dir="workspace/output/../../tmp")

    def test_export_report_rejects_path_like_basename(self):
        with self.assertRaisesRegex(ValueError, "letters"):
            export_report(VALID_RECORDS, basename="../escape")

    def test_source_exposes_parseable_input_and_output_schema(self):
        function_hints = get_type_hints(export_report, include_extras=True)
        input_hints = get_type_hints(ResearchRecord, include_extras=True)
        output_hints = get_type_hints(ExportResult, include_extras=True)

        self.assertIn("records", function_hints)
        self.assertIn("return", function_hints)
        self.assertIn("competitor", input_hints)
        self.assertIn("confidence", input_hints)
        self.assertIn("markdown_path", output_hints)
        self.assertIn("record_count", output_hints)


if __name__ == "__main__":
    unittest.main()
