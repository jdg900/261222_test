"""reservations의 기능 · 테스트 ID 검사(공통 코드: catalog/tests/ids.py)."""

from django.test import SimpleTestCase

from catalog.tests import ids


class ReservationIdTest(SimpleTestCase):
    def test_feature_map_ids(self):
        self.assertEqual(ids.app_errors("reservations", ("PICKUP",)), [])
