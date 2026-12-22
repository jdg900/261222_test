"""문제 1 상품 목록 — 회귀 테스트. 고치기 전후 모두 통과해야 한다(harness/CONTRACT-1.md 「지킬 기능」)."""

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows


class ProductListFeatureTest(TestCase):
    def setUp(self):
        self.cake = make_category("케이크", "cake", display_order=1)

    def rows(self, url="/products/"):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return read_rows(response.content)

    def cells(self, col, url="/products/"):
        return {name: row[col] for name, row in by_name(self.rows(url)).items()}

    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products(self):
        for i in range(1, 6):
            make_product(f"판매 {i}", self.cake)
        make_product("판매 중지", self.cake, is_active=False)
        self.assertEqual(names(self.rows()), ["판매 1", "판매 2", "판매 3", "판매 4", "판매 5"])
        self.assertEqual(names(self.rows("/products/?category=cake")), ["판매 1", "판매 2", "판매 3", "판매 4", "판매 5"])

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name(self):
        cake = self.cake
        bread = make_category("식빵", "bread", display_order=3)
        cookie = make_category("쿠키", "cookie", display_order=2)  # 종류 순서가 등록 순서 · 이름순과 다르다
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("버터 쿠키", cookie)
        make_product("녹차 롤", cake)
        self.assertEqual(names(self.rows()), ["녹차 롤", "호두 롤", "버터 쿠키", "우유 식빵"])

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_three_ingredients_boundary(self):
        # 재료는 가나다순의 거꾸로 넣는다.
        make_product("재료 셋", self.cake, ingredients=["호두", "버터", "밀가루"])
        make_product("재료 넷", self.cake, ingredients=["호두", "설탕", "버터", "밀가루"])
        make_product("재료 다섯", self.cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        self.assertEqual(
            self.cells("ingredients"),
            {
                "재료 셋": "밀가루, 버터, 호두",
                "재료 넷": "밀가루, 버터, 설탕 외 1개",
                "재료 다섯": "달걀, 밀가루, 버터 외 2개",
            },
        )

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_open_stores_only_and_soldout(self):
        open1, open2 = make_store("본점"), make_store("강남점")
        closed = make_store("수원점", is_open=False)
        # 리뷰를 함께 넣는다: 재고와 리뷰를 한 번에 JOIN해 합계가 부풀려지는 실수를 잡는다.
        make_product("영업 합계", self.cake, stocks=[(open1, 3), (open2, 4), (closed, 10)], reviews=[4, 5, 3])
        make_product("휴업만", self.cake, stocks=[(closed, 5)])
        make_product("재고 0", self.cake, stocks=[(open1, 0)])
        make_product("재고 1", self.cake, stocks=[(open1, 1)])
        make_product("재고 행 없음", self.cake)
        self.assertEqual(
            self.cells("stock"),
            {"영업 합계": "7개", "휴업만": "품절", "재고 0": "품절", "재고 1": "1개", "재고 행 없음": "품절"},
        )

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rating_without_hidden_reviews(self):
        make_product("경계 위", self.cake, reviews=[4, 4, 5, 4, (1, True)])  # 17/4 = 4.25
        make_product("경계 아래", self.cake, reviews=[4] * 19 + [5] * 6)  # 106/25 = 4.24
        make_product("리뷰 없음", self.cake)
        make_product("숨김만", self.cake, reviews=[(1, True)])
        make_product("리뷰 하나", self.cake, reviews=[5])
        self.assertEqual(
            self.cells("rating"),
            {
                "경계 위": "4.3 (4)",
                "경계 아래": "4.2 (25)",
                "리뷰 없음": "리뷰 없음",
                "숨김만": "리뷰 없음",
                "리뷰 하나": "5.0 (1)",
            },
        )

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_own_detail(self):
        make_product("녹차 롤", self.cake, slug="cake-001")
        make_product("호두 롤", self.cake, slug="cake-002")
        self.assertEqual(self.cells("href"), {"녹차 롤": "/products/cake-001/", "호두 롤": "/products/cake-002/"})
        for name, href in self.cells("href").items():
            self.assertContains(self.client.get(href), f'<h1 id="product-name">{name}</h1>', html=True)

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_changes_show_on_next_request(self):
        main, other = make_store("본점"), make_store("강남점")
        product = make_product("호두 롤", self.cake, stocks=[(main, 3), (other, 4)], reviews=[4])

        def shown():
            row = by_name(self.rows())["호두 롤"]
            return row["stock"], row["rating"]

        self.assertEqual(shown(), ("7개", "4.0 (1)"))
        Stock.objects.filter(product=product, store=main).update(quantity=8)
        self.assertEqual(shown(), ("12개", "4.0 (1)"))
        review = Review.objects.create(product=product, rating=5)
        self.assertEqual(shown(), ("12개", "4.5 (2)"))
        Review.objects.filter(pk=review.pk).update(is_hidden=True)
        self.assertEqual(shown(), ("12개", "4.0 (1)"))
        Stock.objects.filter(product=product).update(quantity=0)
        self.assertEqual(shown(), ("품절", "4.0 (1)"))

    # 상품 상세의 별점도 목록과 같게 보인다
    def test_c1_detail_rating_matches_list(self):
        cases = [
            ("경계 위", [4, 4, 5, 4, (1, True)], "4.3 (4)"),
            ("경계 아래", [4] * 19 + [5] * 6, "4.2 (25)"),
            ("리뷰 없음", [], "리뷰 없음"),
            ("리뷰 하나", [5], "5.0 (1)"),
        ]
        products = [(make_product(name, self.cake, reviews=reviews), expected) for name, reviews, expected in cases]
        listed = self.cells("rating")
        for product, expected in products:
            with self.subTest(product.name):
                self.assertEqual(listed[product.name], expected)
                self.assertContains(
                    self.client.get(f"/products/{product.slug}/"),
                    f'<h2>리뷰 <span class="muted">{expected}</span></h2>',
                    html=True,
                )

    # 종류를 고르면 그 종류만 보이고, 없는 종류는 404다
    def test_c2_category_filter(self):
        bread = make_category("식빵", "bread", display_order=2)
        make_product("호두 롤", self.cake)
        make_product("우유 식빵", bread)
        self.assertEqual(names(self.rows("/products/?category=cake")), ["호두 롤"])
        self.assertEqual(names(self.rows("/products/?category=bread")), ["우유 식빵"])
        self.assertEqual(self.client.get("/products/?category=none").status_code, 404)

    # 제목 옆에 목록에 보이는 상품 수가 나온다
    def test_c3_row_count(self):
        make_product("녹차 롤", self.cake)
        make_product("호두 롤", self.cake)
        make_product("판매 중지", self.cake, is_active=False)
        self.assertContains(self.client.get("/products/"), '<span class="muted" id="row-count">2개</span>', html=True)

    # 종류 칸에 그 상품의 종류 이름이 보인다
    def test_c4_category_column(self):
        bread = make_category("식빵", "bread", display_order=2)
        make_product("호두 롤", self.cake)
        make_product("우유 식빵", bread)
        self.assertEqual(self.cells("category"), {"호두 롤": "케이크", "우유 식빵": "식빵"})

    # 정가가 보이고, 골드 회원에게는 회원가 칸이 더 보인다
    def test_c5_price_and_member_price(self):
        make_product("호두 파운드", self.cake, price=4350)
        row = self.rows()[0]
        self.assertEqual(row["price"], "4,350원")
        self.assertNotIn("member_price", row)
        self.client.post("/member/tier/", {"tier": "gold"})
        row = self.rows()[0]
        self.assertEqual((row["price"], row["member_price"]), ("4,350원", "3,910원"))  # 3,915원에서 10원 미만 버림

    # 판매 중인 상품이 없으면 안내 문구가 보인다
    def test_c6_empty_list_notice(self):
        notice = "판매 중인 상품이 없습니다."
        make_product("판매 중지", self.cake, is_active=False)
        self.assertContains(self.client.get("/products/"), notice)
        make_product("호두 롤", self.cake)
        self.assertNotContains(self.client.get("/products/"), notice)
