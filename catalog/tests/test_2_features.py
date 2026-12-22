"""문제 2 회원가 — 지킬 기능(회귀 테스트). 기준: harness/CONTRACT-2.md 「지킬 기능」."""

from django.test import TestCase

from catalog.models import Order, OrderLine
from catalog.tests.factories import make_category, make_product
from catalog.tests.pages import read_rows
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier


class MemberPriceFeatureTest(TestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price(self):
        cases = [  # 데이터셋 한 줄 = 한 행
            (4350, "basic", 2, {"list": "4,350원", "detail": "4,350원", "cart_unit": "4,350원", "cart_line": "8,700원",
                                "cart_total": "8,700원", "order_unit": "4,350원", "order_total": "8,700원", "banner": ""}),
            (4350, "gold", 2, {"list": "3,910원", "detail": "3,910원"}),  # 대조 행: 장바구니 단가는 C1이 맡는다
            (2995, "basic", 3, {"list": "2,995원", "detail": "2,995원", "cart_unit": "2,995원", "cart_line": "8,985원",
                                "cart_total": "8,985원", "order_unit": "2,995원", "order_total": "8,985원", "banner": ""}),
        ]
        for price, tier, quantity, expected in cases:
            with self.subTest(price=price, tier=tier):
                product = make_product("빵", make_category(), price=price)  # Given
                seen = screen_prices(self.client, product.slug, quantity=quantity, tier=tier)  # When
                self.assertEqual({key: seen[key] for key in expected}, expected)  # Then

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_member_price(self):
        for price, expected in [(4350, "3,910원"), (5000, "4,500원")]:  # 데이터셋 한 줄 = 한 행
            with self.subTest(price=price):
                product = make_product("빵", make_category(), price=price)  # Given
                seen = screen_prices(self.client, product.slug, tier="gold")  # When
                self.assertEqual((seen["list"], seen["detail"]), (expected, expected))  # Then

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_amounts_and_total(self):
        cases = [  # ([(정가, 수량)], 줄 금액, 합계) — 정가 4,345원 · 5,000원의 회원가는 3,910원 · 4,500원
            ([(4345, 2)], [7820], "7,820원"),
            ([(4345, 2), (5000, 1)], [7820, 4500], "12,320원"),
        ]
        for items, lines, total in cases:
            with self.subTest(total=total):
                category = make_category()  # Given
                added = [(make_product("빵", category, price=price), quantity) for price, quantity in items]
                set_tier(self.client, "gold")  # When
                self.client.post("/cart/clear/")
                for product, quantity in added:
                    self.client.post(f"/cart/add/{product.slug}/", {"quantity": quantity})
                cart = self.client.get("/cart/").content.decode("utf-8")
                order_page = self.client.post("/order/", follow=True).content.decode("utf-8")
                shown = [f"{line:,}원" for line in lines]  # Then
                self.assertEqual([row["line_total"] for row in _rows(cart, "data-line")], shown)
                self.assertEqual([row["line_total"] for row in _rows(order_page, "data-line")], shown)
                self.assertEqual((_text(cart, "cart-total"), _text(order_page, "order-total")), (total, total))
                order = Order.objects.latest("id")
                self.assertEqual(order.total, sum(lines))
                saved = OrderLine.objects.filter(order=order).order_by("id").values_list("line_total", flat=True)
                self.assertEqual(list(saved), lines)

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_rate(self):
        for rate, banner in [(10, "골드 회원 10% 할인")]:  # 데이터셋 한 줄 = 한 행(10%는 지금 설정값)
            with self.subTest(rate=rate):
                product = make_product("빵", make_category(), price=4350)  # Given
                set_tier(self.client, "gold")  # When
                pages = {url: self.client.get(url) for url in
                         ["/", "/products/", f"/products/{product.slug}/", "/cart/", "/reservations/new/"]}
                self.client.post(f"/cart/add/{product.slug}/", {"quantity": 1})
                pages["주문 완료"] = self.client.post("/order/", follow=True)
                shown = {url: _text(page.content.decode("utf-8"), "member-banner") for url, page in pages.items()}  # Then
                self.assertEqual(shown, dict.fromkeys(pages, banner))

    # 기능: 고른 회원 등급이 다음 화면에도 유지되고, 등급 이름과 회원가 칸이 그 등급에 맞게 보인다 (P5) · F-PRICING-009 · T-PRICING-009-FUNC-001
    def test_p5_chosen_tier_is_kept(self):
        cases = [("gold", "골드", "3,910원"), ("basic", "일반", None)]  # 골드를 고른 뒤 일반으로 바꾼다
        product = make_product("빵", make_category(), price=4350)  # Given
        self.client.post(f"/cart/add/{product.slug}/", {"quantity": 1})
        for tier, label, member_price in cases:
            with self.subTest(tier=tier):
                set_tier(self.client, tier)  # When
                listing = self.client.get("/products/").content
                detail = self.client.get(f"/products/{product.slug}/")
                cart = self.client.get("/cart/")
                self.assertContains(detail, f'<option value="{tier}" selected>{label}</option>', html=True)  # Then
                self.assertContains(cart, f"({label} 회원)")
                self.assertEqual(read_rows(listing)[0].get("member_price"), member_price)
                self.assertEqual(_text(detail.content.decode("utf-8"), "member-price"), member_price or "")

    # 기능: 머리글의 장바구니 개수는 담은 수량의 합이고, 주문하면 0이 된다 (P6) · F-COMMON-001 · T-COMMON-001-FUNC-001
    def test_p6_cart_count(self):
        for quantities, count, orders in [([], 0, 0), ([2], 2, 1), ([2, 1], 3, 1)]:
            with self.subTest(quantities=quantities):
                category = make_category()  # Given
                added = [(make_product("빵", category), quantity) for quantity in quantities]
                before = Order.objects.count()
                self.client.post("/cart/clear/")  # When
                for product, quantity in added:
                    self.client.post(f"/cart/add/{product.slug}/", {"quantity": quantity})
                filled = self.client.get("/")
                self.client.post("/order/")
                ordered = self.client.get("/")
                self.assertContains(filled, f"장바구니 ({count})")  # Then
                self.assertContains(ordered, "장바구니 (0)")
                self.assertEqual(Order.objects.count() - before, orders)
