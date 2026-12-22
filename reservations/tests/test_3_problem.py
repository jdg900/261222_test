"""문제 3 픽업 예약 — 재현 테스트. 고치기 전에는 실패하는 것이 정상이고, 고친 뒤 통과해야 한다(harness/CONTRACT-3.md 「재현 테스트」).

지금 시각은 2026-12-01(화) 14:00 서울 시각으로 고정한다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
DONE = "예약 완료"
MSG_CLOSED = "선택한 날({}요일)은 {} 휴무일입니다."
MSG_OVER = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {}개)."


class PickupProblemTest(TestCase):
    def setUp(self):
        self.enterContext(frozen_now(NOW))
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.campagne = make_product("호두 깜빠뉴", make_category("빵", "bread"), slug="walnut-campagne")
        DailyCapacity.objects.create(store=self.store, product=self.campagne, daily_limit=12)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday(self):
        gangnam = make_pickup_store("강남점", opens=8, closes=20, closed_weekday=6)
        closed_main = MSG_CLOSED.format("월", "본점")
        for store, date, time, expected, saved in [
            (self.store, "2026-12-07", "11:00", closed_main, 0),  # 월
            (self.store, "2026-12-06", "11:00", DONE, 1),  # 일
            (self.store, "2026-12-08", "11:00", DONE, 1),  # 화
            (self.store, "2026-12-07", "20:00", closed_main, 0),  # 휴무 안내가 영업시간 안내보다 먼저
            (gangnam, "2026-12-06", "11:00", MSG_CLOSED.format("일", "강남점"), 0),
            (gangnam, "2026-12-05", "11:00", DONE, 1),  # 토
            (gangnam, "2026-12-07", "11:00", DONE, 1),  # 월
        ]:
            with self.subTest(store=store.name, date=date, time=time):
                Reservation.objects.all().delete()  # Given
                result = reserve(self.client, store, "walnut-campagne", 2, date, time)  # When
                shown = DONE if result["ok"] else result["message"]  # Then
                self.assertEqual((shown, tuple(saved_counts().values())), (expected, (saved, saved)))

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_across_times(self):
        for prior_at, quantity, expected, saved in [
            ("2026-12-02 11:00", 3, MSG_OVER.format(2), (1, 0)),  # 10 + 3 > 12
            ("2026-12-02 11:00", 2, DONE, (2, 1)),  # 10 + 2 = 12
            ("2026-12-02 11:00", 10, MSG_OVER.format(2), (1, 0)),  # 본 증상: 10개씩 20개
            ("2026-12-02 08:00", 3, MSG_OVER.format(2), (1, 0)),  # 서울 08:00은 UTC로는 전날이다
        ]:
            with self.subTest(prior_at=prior_at, quantity=quantity):
                Reservation.objects.all().delete()  # Given
                Reservation.objects.create(store=self.store, product=self.campagne, quantity=10,
                                           pickup_at=at(prior_at), created_at=at(NOW))
                result = reserve(self.client, self.store, "walnut-campagne", quantity, "2026-12-02", "12:00")  # When
                shown = DONE if result["ok"] else result["message"]  # Then
                self.assertEqual((shown, tuple(saved_counts().values())), (expected, saved))
