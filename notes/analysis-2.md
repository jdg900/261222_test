# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

코드는 고치지 않았다. 근거: 코드(파일:줄), `harness/CONTRACT-2.md` 재현 표, 저장소 검색, 같은 식을 파이썬으로 계산한 값, `db.sqlite3` 읽기 전용 조회.

## 1. 요청이 지나가는 길

1. 등급 선택: `catalog/urls.py:11` → `shop_views.py:32-37` `set_tier` → 세션 `member_tier`
2. 머리글: `bakery/settings.py:43` → `catalog/context_processors.py:6-13` → `templates/base.html:57` → `templates/partials/header_extra.html:11`(배너)
3. 목록: `urls.py:9` → `views.py:27-50` `product_list` → `product_list.html:22` `member_price` 필터 → `templatetags/member.py:14-18`
4. 상세: `urls.py:10` → `shop_views.py:14-28` `product_detail` → `product_detail.html:9`
5. 장바구니: `urls.py:12-13` → `shop_views.py:41-50` `cart_add`, `:59-75` `cart_view` → `cart.html:13-20`
6. 주문: `urls.py:15-16` → `shop_views.py:79-101` `order_create`(`Order` · `OrderLine` 저장) → `:104-106` `order_complete` → `order_complete.html:12-19`(저장된 값을 그대로 표시)

## 2. 원인: 회원가를 곳곳에서 따로 계산한다

| 화면 | 코드 | 할인율 | 끝자리 | 정가 4,350원 |
|---|---|---|---|---|
| 목록 | `member.py:16-18` | 설정 | 버림 | 3,910 |
| 상세 | `shop_views.py:17-19` | 설정 | 버림 | 3,910 |
| 장바구니 | `shop_views.py:70` | `0.9` 직접 | **반올림** | **3,920** (2개 7,840) |
| 주문 | `shop_views.py:92` | `0.9` 직접 | 버림 | 3,910 (2개 7,820) |
| 배너 | `header_extra.html:11` | 「10%」 직접 | — | 「골드 회원 10% 할인」 |

- 계산이 재현 표의 다섯 값과 모두 맞는다.
- 장바구니 3,920: `4350 * 0.9` = `3915.0`(float) → `Decimal(3915).quantize(Decimal("1E1"), ROUND_HALF_UP)` = 3,920. 상세 3,910: `4350*90//100` = 3915 → `3915 - 3915 % 10` = 3,910.
- 다른 정가: 5,000 → 모두 4,500. 2,990 → 모두 2,690. 4,340 → 상세 3,900 / 장바구니 3,910. 4,360 → 모두 3,920. 끝자리를 버리기 전 값의 일의 자리가 5 이상일 때만 어긋난다.
- 지금 DB의 판매 중 상품 600개 중 293개가 장바구니에서 규칙과 다른 단가가 된다(같은 식으로 계산한 값, 화면에서 재지 않음).
- 주문 식은 10%에서는 정가 0~100,000원 모두 규칙과 같다. 설정을 따르지 않는 것이 문제다.

### 15%로 바꿀 때 지금 코드로 고칠 곳: 4곳

| # | 파일:줄 | 내용 |
|---|---|---|
| 1 | `bakery/settings.py:69` | 설정 값(운영팀이 바꾸는 정상적인 한 곳) |
| 2 | `catalog/shop_views.py:70` | 장바구니 `0.9`(반올림도 버림으로 바꿔야 함) |
| 3 | `catalog/shop_views.py:92` | 주문 `0.9` |
| 4 | `templates/partials/header_extra.html:11` | 배너 「10%」 |

- 검색 근거: 앱 코드의 `*.py · *.html · *.js · *.css · *.json`에서 `discount|할인|0.1|0.9|90|10%|DISCOUNT|RATE|percent|round(|floor|ceil|quantize|//10|/100`을 검색했다. `source_report()` 결과도 설정 참조 2곳(`shop_views.py:17`, `member.py:16`), 하드코딩 3곳(위 2~4)이다.
- 주석 `shop_views.py:69`, `:92` 끝의 「10%」는 동작이 아니라서 세지 않았다(고치지 않으면 틀린 설명으로 남는다).
- 목록 · 상세는 설정만 바꾸면 따라간다(15%: 3,690원). 배너 · 장바구니 · 주문은 그대로다.

## 3. 고치는 방법 두 가지

### 방법 A — `catalog/templatetags/member.py`를 계산의 한 곳으로 (추천)

- `member.py`: 할인율을 읽는 함수 하나를 두고 `member_price`가 그것을 쓴다(설정 접근 1곳)
- `shop_views.py`: 상세 · 장바구니 · 주문이 `member_price`를 부른다
- `context_processors.py`: 배너에 쓸 할인율을 그 함수에서 받아 넘긴다
- `header_extra.html`: 「10%」 자리를 변수로 바꾼다

### 방법 B — 새 모듈 `catalog/pricing.py`

- 할인율 읽기와 회원가 계산을 새 파일에 두고 `member.py`(필터) · `shop_views.py` · `context_processors.py`가 부른다. 템플릿 수정은 A와 같다.

| 기준 | A | B |
|---|---|---|
| 바꾸는 파일 | 4 | 5 (새 파일 포함) |
| 10%에서 규칙에 따른 화면 값 | 같음 | 같음 |
| 구조 | 뷰 · context processor가 templatetags 모듈을 가져다 씀 | 계산이 화면 코드 밖에 있음 |
| 제약 2 | templatetags를 「뷰 · 템플릿」이 아니라고 볼 때 지킴 | 해석 여지 없이 지킴 |

**추천 A.** 파일이 적고 화면 값이 같다. 제약 1(설정 한 곳), 제약 3(설정 값 그대로), 제약 4(표시 형식 · 구성 그대로)를 지킨다.

구현할 때 주의:

- 일반 등급은 지금처럼 **정가 그대로** 써야 한다(P1). `member_price(price, "basic")`는 끝자리를 버리므로 1원 단위 정가가 깎인다(지금 판매 상품에는 그런 정가가 없지만 규칙은 정가다).
- `product_detail`의 지역 변수 이름 `member_price`가 가져온 함수 이름을 가리지 않게 한다.

고친 뒤 예상 값(계산, 미측정): 10%에서 다섯 화면 3,910원 · 합계 7,820원 · 「골드 회원 10% 할인」. 15% 덮어쓰기에서 3,690원 · 7,380원 · 「골드 회원 15% 할인」.

한계: 이미 저장된 주문의 금액은 다시 계산하지 않는다(주문 때 값 유지). 운영팀이 15%를 적용하면 10% 값 `3,910원`을 고정한 `catalog/tests/test_1_features.py`의 C5 테스트는 `override_settings` 없이는 실패한다(이번 수정 범위 밖).

## 4. 영향 범위

- 수정 파일: `catalog/templatetags/member.py`, `catalog/shop_views.py`, `catalog/context_processors.py`, `templates/partials/header_extra.html`
- 건드리지 않을 파일: `bakery/settings.py`, `catalog/models.py`, `catalog/views.py`, `catalog/urls.py`, `templates/catalog/*.html`, `templates/base.html`, `templates/partials/nav_extra.html`, `catalog/templatetags/bakery_format.py`, `reservations/`, `templates/reservations/`, 테스트 · `harness/` · seed
- 함께 영향받는 화면: 홈 · 픽업 예약 · 예약 완료 · 주문 완료(머리글의 배너 · 등급 선택 · 장바구니 개수)

## 5. 지킬 기능 후보

| 기능 | 검증 기준 번호 |
|---|---|
| 일반 등급은 모든 화면에서 정가 | P1 |
| 골드 회원가 = 할인 후 10원 미만 버림 | P2 |
| 줄 금액 = 단가 × 수량, 합계 = 줄 금액의 합 | P3 |
| 배너 할인율 = 실제 할인율, 일반 등급에는 배너 없음 | P4 |
| 고른 등급이 다음 화면에도 유지되고 등급 이름이 보인다 | 새 기능 |
| 머리글의 장바구니 개수 | 새 기능 |
| 장바구니 담기(수량 누적) · 비우기 · 빈 장바구니 안내 | 새 기능 |
| 주문하면 주문이 저장되고 장바구니가 비며, 빈 장바구니는 주문되지 않는다 | 새 기능 |
| 주문 완료 화면은 저장한 주문 금액을 보여 준다 | 새 기능 |
