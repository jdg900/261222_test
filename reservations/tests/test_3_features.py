"""문제 3 픽업 예약 — 회귀 테스트. 고치기 전후 모두 통과해야 한다(harness/CONTRACT-3.md 「지킬 기능」).

지금 시각은 2026-12-01(화) 14:00 서울 시각으로 고정한다. 휴무 요일 판단은 재현 테스트의 몫이라
접수를 확인하는 픽업 날짜는 화~토요일로 잡는다.
"""

import re

from django.test import TestCase
from django.utils.html import strip_tags

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
DONE = "예약 완료"
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_DATE = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_OVER = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {}개)."


class PickupFeatureTest(TestCase):
    def setUp(self):
        self.enterContext(frozen_now(NOW))
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.bread = make_category("빵", "bread")
        self.campagne = make_product("호두 깜빠뉴", self.bread, slug="walnut-campagne")
        DailyCapacity.objects.create(store=self.store, product=self.campagne, daily_limit=12)

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_saves_reservation_and_notification(self):
        for date, time, quantity in [("2026-12-02", "11:00", 2)]:  # 2026-12-02 = 수요일
            with self.subTest(date=date, time=time, quantity=quantity):
                Reservation.objects.all().delete()  # Given
                result = reserve(self.client, self.store, "walnut-campagne", quantity, date, time)  # When
                self.assertEqual((result["ok"], tuple(saved_counts().values())), (True, (1, 1)))  # Then

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_opening_hours_boundaries(self):
        for time, expected, saved in [("19:30", DONE, 1), ("19:31", MSG_HOURS, 0), ("08:00", DONE, 1), ("07:59", MSG_HOURS, 0)]:
            with self.subTest(time=time):
                Reservation.objects.all().delete()  # Given
                result = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-02", time)  # When
                shown = DONE if result["ok"] else result["message"]  # Then
                self.assertEqual((shown, tuple(saved_counts().values())), (expected, (saved, saved)))

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_two_hours_lead(self):
        for time, expected, saved in [("16:00", DONE, 1), ("15:59", MSG_LEAD, 0)]:
            with self.subTest(time=time):
                Reservation.objects.all().delete()  # Given
                result = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-01", time)  # When
                shown = DONE if result["ok"] else result["message"]  # Then
                self.assertEqual((shown, tuple(saved_counts().values())), (expected, (saved, saved)))

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_seven_days_range(self):
        for date, time, expected, saved in [
            ("2026-12-01", "16:00", DONE, 1),  # 오늘
            ("2026-11-30", "16:00", MSG_DATE, 0),  # 어제
            ("2026-12-08", "11:00", DONE, 1),  # 7일째
            ("2026-12-09", "11:00", MSG_DATE, 0),  # 8일째
        ]:
            with self.subTest(date=date):
                Reservation.objects.all().delete()  # Given
                result = reserve(self.client, self.store, "walnut-campagne", 2, date, time)  # When
                shown = DONE if result["ok"] else result["message"]  # Then
                self.assertEqual((shown, tuple(saved_counts().values())), (expected, (saved, saved)))

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_boundaries(self):
        for quantity, expected, saved in [(1, DONE, 1), (0, MSG_QUANTITY, 0), (10, DONE, 1), (11, MSG_QUANTITY, 0)]:
            with self.subTest(quantity=quantity):
                Reservation.objects.all().delete()  # Given
                result = reserve(self.client, self.store, "walnut-campagne", quantity, "2026-12-02", "11:00")  # When
                shown = DONE if result["ok"] else result["message"]  # Then
                self.assertEqual((shown, tuple(saved_counts().values())), (expected, (saved, saved)))

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_daily_limit(self):
        for prior, quantity, expected, saved in [
            (10, 2, DONE, (2, 1)),  # 10 + 2 = 12, 한도를 딱 채운다
            (10, 3, MSG_OVER.format(2), (1, 0)),
            (12, 1, MSG_OVER.format(0), (1, 0)),
        ]:
            with self.subTest(prior=prior, quantity=quantity):
                Reservation.objects.all().delete()  # Given
                Reservation.objects.create(store=self.store, product=self.campagne, quantity=prior,
                                           pickup_at=at("2026-12-02 12:00"), created_at=at(NOW))
                result = reserve(self.client, self.store, "walnut-campagne", quantity, "2026-12-02", "12:00")  # When
                shown = DONE if result["ok"] else result["message"]  # Then
                self.assertEqual((shown, tuple(saved_counts().values())), (expected, saved))

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_first_broken_rule_only(self):
        for what, prior_at, quantity, date, time, expected in [
            ("수량 > 날짜 · 시각", None, 11, "2026-12-09", "20:00", MSG_QUANTITY),
            ("수량 > 휴무(월)", None, 11, "2026-12-07", "11:00", MSG_QUANTITY),
            ("날짜 > 시각", None, 2, "2026-12-09", "20:00", MSG_DATE),
            ("날짜 > 휴무(월)", None, 2, "2026-12-14", "11:00", MSG_DATE),
            ("영업시간 > 2시간", None, 2, "2026-12-01", "07:00", MSG_HOURS),
            ("영업시간 > 한도", "2026-12-02 20:00", 3, "2026-12-02", "20:00", MSG_HOURS),
            ("2시간 > 한도", "2026-12-01 15:00", 3, "2026-12-01", "15:00", MSG_LEAD),
        ]:
            with self.subTest(what=what):
                Reservation.objects.all().delete()  # Given
                if prior_at:
                    Reservation.objects.create(store=self.store, product=self.campagne, quantity=10,
                                               pickup_at=at(prior_at), created_at=at(NOW))
                result = reserve(self.client, self.store, "walnut-campagne", quantity, date, time)  # When
                saved = (1 if prior_at else 0, 0)  # Then
                self.assertEqual((result["message"], tuple(saved_counts().values())), (expected, saved))

    # 기능: 다른 날 · 다른 매장 · 다른 상품의 예약은 한도에 세지 않는다 (SCOPE) · F-PICKUP-010 · T-PICKUP-010-FUNC-001
    def test_scope_counts_only_same_day_store_product(self):
        gangnam = make_pickup_store("강남점", closed_weekday=6)
        other = make_product("우유 식빵", self.bread, slug="milk-bread")
        for what, prior_at, store, product in [
            ("앞날", "2026-12-02 12:00", self.store, self.campagne),
            ("뒷날", "2026-12-04 12:00", self.store, self.campagne),
            ("다른 매장", "2026-12-03 12:00", gangnam, self.campagne),
            ("다른 상품", "2026-12-03 12:00", self.store, other),
        ]:
            with self.subTest(what=what):
                Reservation.objects.all().delete()  # Given
                Reservation.objects.create(store=store, product=product, quantity=10,
                                           pickup_at=at(prior_at), created_at=at(NOW))
                result = reserve(self.client, self.store, "walnut-campagne", 10, "2026-12-03", "12:00")  # When
                self.assertEqual((result["ok"], tuple(saved_counts().values())), (True, (2, 1)))  # Then

    # 기능: 한도를 정하지 않은 상품의 하루 한도는 20개다 (DEF) · F-PICKUP-011 · T-PICKUP-011-FUNC-001
    def test_def_default_daily_limit(self):
        product = make_product("우유 식빵", self.bread, slug="milk-bread")
        for prior, expected, saved in [(10, DONE, (2, 1)), (11, MSG_OVER.format(9), (1, 0))]:
            with self.subTest(prior=prior):
                Reservation.objects.all().delete()  # Given
                Reservation.objects.create(store=self.store, product=product, quantity=prior,
                                           pickup_at=at("2026-12-02 12:00"), created_at=at(NOW))
                result = reserve(self.client, self.store, "milk-bread", 10, "2026-12-02", "12:00")  # When
                shown = DONE if result["ok"] else result["message"]  # Then
                self.assertEqual((shown, tuple(saved_counts().values())), (expected, saved))

    # 기능: 예약 현황 표는 그날 예약 합계와 「한도 초과」를 보여 준다 (BOARD) · F-PICKUP-012 · T-PICKUP-012-FUNC-001
    def test_board_daily_total_and_over_mark(self):
        for evening, total, state in [(10, "12개", "정상"), (11, "13개", "한도 초과")]:
            with self.subTest(total=total):
                Reservation.objects.all().delete()  # Given
                for pickup, quantity in [("2026-12-02 08:00", 2), ("2026-12-02 19:30", evening)]:  # 서울 08:00은 UTC로는 전날
                    Reservation.objects.create(store=self.store, product=self.campagne, quantity=quantity,
                                               pickup_at=at(pickup), created_at=at(NOW))
                html = self.client.get("/reservations/new/").content.decode("utf-8")  # When
                cells = dict(re.findall(r'data-col="(\w+)">(.*?)</td>', html, flags=re.S))  # Then
                self.assertEqual(
                    (html.count('data-col="date"'), cells["date"], cells["total"], cells["limit"], strip_tags(cells["state"])),
                    (1, "12-02(수)", total, "12개", state),
                )
