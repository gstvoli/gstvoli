import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import update_languages as stats


class LanguageStatsTests(unittest.TestCase):
    def test_percentages_use_all_languages_and_escape_names(self):
        totals = {"A&B": 50, **{f"Lang{i}": 10 for i in range(1, 6)}, "Other": 1}
        css, rows = stats.render(totals)
        self.assertIn("49.50%", rows)
        self.assertIn("width:99.01px", css)
        self.assertIn("A&amp;B", rows)
        self.assertNotIn(">Other<", rows)
        ET.fromstring(f"<svg>{rows}</svg>")

    def test_updates_are_idempotent_and_preserve_other_content(self):
        original = stats.SVG.read_text(encoding="utf-8")
        result = stats.update_svg(original, {"Python": 30, "HTML": 70})
        self.assertEqual(result, stats.update_svg(result, {"Python": 30, "HTML": 70}))
        self.assertIn("BATTLE CHIP FOLDER", result)
        ET.fromstring(result)

    def test_collect_only_owned_non_forks_and_paginates(self):
        repos = [{"owner": {"login": "user"}, "fork": True}] * 99
        repos.append({"owner": {"login": "user"}, "fork": False, "full_name": "user/one"})

        def fake_api(path, token):
            if path == "/user":
                return {"login": "user"}
            if path.startswith("/user/repos?") and parse_qs(urlsplit(path).query)["page"] == ["1"]:
                return repos
            if path.startswith("/user/repos?") and parse_qs(urlsplit(path).query)["page"] == ["2"]:
                return [{"owner": {"login": "other"}, "fork": False}]
            if path == "/repos/user/one/languages":
                return {"Python": 30}
            self.fail(f"Unexpected request: {path}")

        with patch.object(stats, "get_json", side_effect=fake_api):
            self.assertEqual(stats.collect_languages("token", "user"), {"Python": 30})

    def test_rejects_wrong_account_and_missing_markers(self):
        with patch.object(stats, "get_json", return_value={"login": "someone-else"}):
            with self.assertRaises(ValueError):
                stats.collect_languages("token", "user")
        with self.assertRaises(ValueError):
            stats.update_svg("<svg/>", {"Python": 1})


if __name__ == "__main__":
    unittest.main()
