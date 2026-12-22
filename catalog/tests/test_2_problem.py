"""문제 2 회원가 — 재현 테스트(고치기 전에는 실패가 정상). 기준: harness/CONTRACT-2.md 「재현 테스트」."""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import follow_report, source_report


class MemberPriceProblemTest(TestCase):
    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_matches_detail(self):
        for price, unit, total in [(4350, "3,910원", "7,820원"), (4340, "3,900원", "7,800원")]:
            with self.subTest(price=price):
                product = make_product("빵", make_category(), price=price)  # Given
                seen = screen_prices(self.client, product.slug, quantity=2, tier="gold")  # When
                self.assertEqual((seen["detail"], seen["cart_unit"]), (unit, unit))  # Then
                self.assertEqual((seen["cart_total"], seen["order_total"]), (total, total))

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    @override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15})
    def test_g1_screens_follow_setting(self):
        make_product("호두 깜빠뉴", make_category(), price=4350, slug="walnut-campagne")  # Given
        report = follow_report(screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold"))  # When
        stale = {name: value for name, (follows, value) in report.items() if not follows}  # Then
        self.assertEqual(stale, {}, f"15%를 따르지 않는 화면: {', '.join(stale)}")

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_single_source_of_rate(self):  # Given: 지금의 앱 코드(넣을 데이터 없음)
        report = source_report()  # When
        found = (len(report["setting_reads"]), len(report["literals"]))  # Then
        self.assertEqual(found, (1, 0), f"설정 참조 {found[0]}곳 · 하드코딩 {found[1]}곳")
