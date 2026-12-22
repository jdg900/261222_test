"""catalog의 기능 · 테스트 ID 검사와, 검사가 잘못된 표를 실제로 잡는지 보는 자체 테스트."""

from django.test import SimpleTestCase

from catalog.tests import ids

HEADER = "| 기능 ID | 기능 | 코드 | 테스트 | 번호 |\n|---|---|---|---|---|\n"


def rows(*cells):
    """(기능 ID, 테스트 칸) 목록으로 만든 매핑 표."""
    return ids.read_map(HEADER + "\n".join(f"| {feature} | 기능 | 코드 | {tests} | P1 |" for feature, tests in cells))


class CatalogIdTest(SimpleTestCase):
    def test_feature_map_ids(self):
        self.assertEqual(ids.app_errors("catalog", ("CATALOG", "PRICING", "COMMON")), [])


class IdCheckSelfTest(SimpleTestCase):
    LABEL = "catalog.tests.test_2_x.XTest.test_a"

    def test_catches_bad_format_and_mismatch(self):
        errors = ids.format_errors(rows(("F-PRICE-1", ""), ("F-PRICING-001", f"`T-PRICING-002-FUNC-001` → `{self.LABEL}`")))
        self.assertEqual(len(errors), 2, errors)

    def test_catches_duplicates(self):
        entry = f"`T-PRICING-001-FUNC-001` → `{self.LABEL}`"
        errors = ids.format_errors(rows(("F-PRICING-001", entry), ("F-PRICING-001", entry)))
        self.assertEqual(len(errors), 2, errors)

    def test_catches_missing_label(self):
        table = rows(("F-PRICING-001", f"`T-PRICING-001-FUNC-001` → `{self.LABEL}`"))
        self.assertEqual(len(ids.missing_labels(table, ("PRICING",))), 1)

    def test_catches_comment_mismatch_both_ways(self):
        table = rows(("F-PRICING-001", f"`T-PRICING-001-FUNC-001` → `{self.LABEL}`"))
        source = "class XTest:\n    # 기능: 값 (P1) · F-PRICING-001 · {}\n    def test_a(self):\n        pass\n"
        prefixes = ("catalog.tests.test_2_",)
        match = {"catalog.tests.test_2_x": source.format("T-PRICING-001-FUNC-001")}
        differ = {"catalog.tests.test_2_x": source.format("T-PRICING-001-FUNC-002")}
        self.assertEqual(ids.comment_errors(table, match, prefixes), [])
        self.assertEqual(len(ids.comment_errors(table, differ, prefixes)), 2)
