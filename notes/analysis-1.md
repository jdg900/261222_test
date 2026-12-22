# 문제 1 원인 분석 — 상품 목록이 상품 수만큼 느려진다

코드는 고치지 않았다. 근거: 코드(파일:줄), `harness/CONTRACT-1.md` 재현 표, 디버그 바의 `?sql=1` 쿼리 패턴.

## 1. 요청이 지나가는 길

1. `catalog/urls.py:9` — `products/` → `views.product_list`
2. `catalog/views.py:27-40` — 판매 중 상품을 종류 순서 · 이름순으로 조회(관계 데이터는 미리 읽지 않음), 종류 필터는 `category_nav()`
3. `templates/catalog/product_list.html:18-28` — 상품마다 한 줄을 그리며 모델 속성을 읽음
4. `catalog/models.py:50-73` — 속성을 읽을 때마다 DB에 다시 물음

## 2. 원인: 행마다 나가는 쿼리 5개 (N+1)

| 화면 칸 | 템플릿 | 코드 | 행당 쿼리 |
|---|---|---|---|
| 종류 | `product_list.html:20` `product.category.name` | `views.py:29` 에 `select_related` 없음 | 1 |
| 주요 재료 | `:23` `product.ingredient_names` | `models.py:53` `self.ingredients.order_by("name")` | 1 |
| 재고 | `:24` `product.stock_total` (`with`로 한 번) | `models.py:62` `aggregate` | 1 |
| 평균 별점 | `:27` `product.rating_summary`를 **두 번** 읽음(class 조건, 값) | `models.py:68` `aggregate` | 2 |

상품 수와 무관한 쿼리: 상품 목록 1(`|length`가 읽고 `for`가 재사용) + 종류 필터 1(`views.py:11`), 종류를 고르면 종류 조회 1(`views.py:33`) 추가.

### 계산과 측정 비교

| 화면 | 계산 | 측정 | 일치 |
|---|---|---|---|
| 케이크 | 20×5 + 3 = 103 | 103 | 예 |
| 식빵·하드빵 | 120×5 + 3 = 603 | 603 | 예 |
| 전체 | 600×5 + 2 = 3,002 | 3,002 | 예 |

`?sql=1` 패턴(전체): 리뷰 1,200 · 종류 600 · 재료 600 · 재고 600 · 상품 1 · 종류 필터 1.

## 3. 고치는 방법 두 가지

### 방법 A — 미리 읽어 두고 속성이 그것을 쓴다 (추천)

- `views.py` `product_list`: `select_related("category")`, `prefetch_related`에 `Prefetch(..., to_attr=...)` 세 개
  - 재료: 이름순
  - 재고: 영업 매장만
  - 리뷰: 숨김 제외
- `models.py` 세 속성: 미리 읽은 목록이 있으면 그것으로 계산하고, 없으면 지금처럼 조회(상품 상세는 동작 그대로)
- 템플릿은 그대로. 반올림 · 「외 N개」 · 「품절」 규칙도 그 자리에 그대로.
- 예상 쿼리(계산, 미측정): 전체 5개, 종류 선택 6개 → 검증 기준 G1의 「8개 이하」 안

### 방법 B — 뷰에서 DB가 합계를 계산한다(annotate / subquery)

- 재고 합, 별점 합 · 개수를 subquery로 붙이고 재료만 prefetch
- 속성 이름(`stock_total`, `rating_summary`)에는 annotate 값을 넣을 수 없어 새 이름을 쓰고, 템플릿이나 모델도 바꿔야 함

| 기준 | A | B |
|---|---|---|
| 바꾸는 파일 | 2 (`views.py`, `models.py`) | 3 (`views.py`, `models.py`, 템플릿) |
| 화면 값 | 계산식 그대로 | 표시 규칙을 옮겨 적어야 해서 어긋날 여지 |
| 메모리 | 리뷰 행을 모두 읽음 | 합계만 읽어 더 적음 |

**추천 A.** 파일이 적고 화면 값을 만드는 식이 바뀌지 않는다.

- 제약 1(페이지 나누지 않음): 지킴
- 제약 2(결과 저장 금지): 지킴. 미리 읽은 목록은 그 요청의 객체에만 있다.
- 한계: 쿼리 수는 상품 수와 무관해지지만, 600줄을 그리는 시간은 남는다. 「여는 시간이 함께 늘지 않는다」가 얼마나 충족되는지는 고친 뒤 측정해야 안다.

## 4. 영향 범위

- 수정 파일: `catalog/views.py`, `catalog/models.py`
- 건드리지 않을 파일: `templates/catalog/product_list.html`, `templates/catalog/product_detail.html`, `catalog/shop_views.py`, `catalog/templatetags/member.py`, `catalog/context_processors.py`, `category_nav()` 함수(홈과 공용)
- 함께 영향받는 화면: 상품 상세의 「리뷰」 제목 옆 별점 (`product_detail.html:21`이 `rating_summary`를 씀)
- `ingredient_names` · `stock_total`을 쓰는 곳은 상품 목록뿐(상세는 `shop_views.py:24-25`에서 따로 조회)
- 홈은 영향 없음(`category_nav()`를 바꾸지 않음)

## 5. 지킬 기능 후보

| 기능 | 검증 기준 번호 |
|---|---|
| 판매 중 상품만 보인다 | R1 |
| 종류 순서 · 상품명 가나다순 | R2 |
| 재료 3개까지 + 「외 N개」 | R3 |
| 영업 매장 재고 합, 0이면 「품절」 | R4 |
| 숨김 제외 평균 별점(반올림)과 리뷰 수, 「리뷰 없음」 | R5 |
| 상품명 → 상세 화면 | R6 |
| 재고 · 리뷰 변경이 다음 요청에 보인다 | R7 |
| 상품 상세의 리뷰 제목 별점 | 새 기능 |
| 종류 선택 시 그 종류만 보이고, 없는 종류는 404 | 새 기능 |
| 제목 옆 상품 개수 「N개」 | 새 기능 |
| 종류 칸의 이름 | 새 기능 |
| 정가 칸과 골드 회원의 회원가 칸 | 새 기능 |
| 판매 중인 상품이 없을 때의 안내 문구 | 새 기능 |
