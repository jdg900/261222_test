**결론: 필수 수정은 없습니다. 검사를 한 번 돌린 결과 회귀 6/6, 재현 3/3이 통과했고 `[범위]`도 통과했습니다.**

## 확인 결과

| 확인 | 결과 | 근거 |
|---|---|---|
| 약속한 범위: 앱 파일 | 충족. 승인한 「수정 파일」 4개만 바뀌었습니다. | `[범위] 통과 — baseline-2 뒤 수정 파일 4개 중 4개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로` |
| 약속한 범위: 그 밖의 변경 | 앱 코드 밖에서는 `notes/FEATURE_MAP.md`만 바뀌었습니다. | `git status --short`, `git diff baseline-2` |
| 기능 유지: 영향 범위의 기능 | 문제 2 테스트가 모두 통과합니다. | `[회귀 테스트] 6개 중 6개 통과`, `★ … 6개 중 6개 통과`, `[그 밖의 테스트] test_2_ids.py — 5개 중 5개 통과` |
| 기능 유지: 일반 등급 | 장바구니와 주문은 정가를 그대로 쓰므로 10원 미만 버림이 적용되지 않습니다. | `/Users/jang/Downloads/lab/module/app/catalog/shop_views.py:63-66`, `:85-88` |
| 기능 유지: 바뀌지 않은 호출부 | 목록 템플릿의 `member_price` 필터는 계산이 그대로입니다. 홈, 목록, 예약 화면은 모두 `render(request, …)`라서 배너 값을 받습니다. | `templates/catalog/product_list.html:22`, `catalog/views.py:24,50`, `reservations/views.py:27,39,75,84` |
| 완료 조건 1: 화면마다 같은 금액 (P1~P4) | 충족 | 상세 3,910원, 장바구니 3,910원 / 7,820원, 주문 7,820원, 「골드 회원 10% 할인」 |
| 완료 조건 2: 설정 한 곳만 바꾸면 따라감 | 충족 | `설정 반영 화면 5/5`, `설정 참조 1곳: ['catalog/templatetags/member.py:15']`, `하드코딩 0곳: []` |
| 제약 1~4 | 위반이 없습니다. 설정값은 10 그대로이고, 버림 규칙은 `member.py` 한 곳에만 있으며, 표시 형식과 화면 구성도 그대로입니다. | `bakery/settings.py:69`, `catalog/templatetags/member.py:19-23`, `git diff baseline-2` |
| 테스트 데이터에 맞춘 분기·상수 | 없습니다. | 바뀐 4개 파일의 코드 |

## 지적

필수 수정은 **없음**입니다.

| 구분 | 파일:줄 | 무엇이 문제인가 | 고치는 방법 |
|---|---|---|---|
| 참고 | `/Users/jang/Downloads/lab/module/app/catalog/context_processors.py:14` | 이제 모든 화면이 `MEMBER_DISCOUNT_RATES[tier]`를 읽습니다. 설정에서 등급 키가 빠지면 상세 화면만이 아니라 전 화면이 `KeyError`가 됩니다. 지금 설정과 `set_tier`의 등급 제한으로는 생기지 않습니다. | 지금은 고치지 않아도 됩니다. 운영팀이 설정을 바꿀 때 `basic`과 `gold` 키를 유지하면 됩니다. |
| 참고 | `/Users/jang/Downloads/lab/module/app/catalog/tests/test_2_problem.py:21-26` | 15%에서의 배너는 상품 상세 한 화면만 확인합니다. 다른 화면은 같은 context processor를 쓰므로 따라간다고 코드로 판단했고, 화면별로 직접 재지는 않았습니다. | 테스트는 베이스라인 뒤라 고치지 않습니다. |
| 참고 | `/Users/jang/Downloads/lab/module/app/notes/FEATURE_MAP.md` | 문제 1의 상품 목록·상세 기능도 바뀐 코드를 지납니다. 이번 리뷰에서는 `check.py 2`만 돌려 문제 1과 3의 테스트 통과는 확인하지 않았습니다. | 마무리할 때 `.venv/bin/python harness/check.py all`을 돌립니다. |

검사를 돌리면서 `harness/results/2/measure-after.json`이 저장됐습니다. 커밋하지 않은 상태에서 잰 값(`baseline-2-dirty`)입니다. 그 밖에 리뷰에서 만들거나 고친 파일은 없습니다.

---

# 두 번째 리뷰 — `code-review` 절차, 문제 2 담당 서브에이전트

**결론: 필수 수정은 없습니다.** 범위 `baseline-2...fixed-2`(커밋 `2862df4`). 참고는 Standards 2건, Spec 1건입니다. 테스트 · `check.py` · `mutate.py`는 돌리지 않았고, 아래 판단은 코드와 diff를 읽은 결과입니다.

## Standards

**필수 수정:** 없음. 앱 파일 변경 4개는 「원인 분석 추천안」의 「수정 파일」과 같고, 원인과 직접 관련된 코드만 바꿨습니다. 테스트 · `harness/` · `docs/`는 이 범위에서 바뀌지 않았습니다.

| 구분 | 파일:줄 | 무엇이 문제인가 | 근거 | 고치는 방법 |
|---|---|---|---|---|
| 참고 | `catalog/shop_views.py:63-66`, `85-88` | `if tier == "gold": member_price(...) else: price` 분기가 두 곳에 똑같이 남아 있습니다. 분기만 지울 수는 없습니다. `member_price(2995, "basic")`가 2,990원을 돌려줘 P1이 깨지기 때문입니다. 「회원가」 함수가 일반 등급에서 정가를 보장하지 않아, 다음 호출자가 실수하기 쉽습니다. | smell 「Duplicated Code」(판단 사항) | `member_price`가 할인율 0이면 정가를 그대로 돌려주게 하고, 두 뷰는 분기 없이 부릅니다. |
| 참고 | `catalog/shop_views.py:7`, `catalog/context_processors.py:3` | 뷰와 context processor가 `templatetags` 모듈에서 도메인 계산을 가져옵니다. 템플릿 필터 파일이 계산의 원본 역할까지 합니다. | 설계상 판단 사항. 문서화된 규칙 위반은 아니고, 추천안이 파일 수를 줄이려 택한 방법입니다. | 지금은 그대로 둬도 됩니다. 계산이 늘면 `catalog/pricing.py`로 분리합니다. |

## Spec

**필수 수정:** 없음. 범위 밖 동작도 없습니다.

- **P1:** 장바구니와 주문의 일반 등급은 정가를 그대로 씁니다. 상세와 목록은 일반 등급에서 회원가를 보여 주지 않습니다.
- **P2 · P3:** 상세 · 장바구니 · 주문 · 목록이 모두 `member_price` 하나를 씁니다(정수 계산, 10원 미만 버림). 줄 금액과 합계 로직은 바뀌지 않았습니다.
- **P4 · 완료 조건:** 배너와 금액이 같은 `discount_rate`를 읽어, 설정 한 곳만 바꾸면 다섯 화면이 따라갑니다.
- **제약 1~4:** 설정 접근은 `member.py:15` 한 곳입니다. 뷰와 템플릿에 할인 숫자나 끝자리 규칙이 없습니다. 설정값과 표시 형식은 그대로입니다.

| 구분 | 파일:줄 | 무엇이 문제인가 | 근거 | 고치는 방법 |
|---|---|---|---|---|
| 참고 | `catalog/context_processors.py:14` | 설정에 없는 등급이면 `discount_rate(tier)`가 `KeyError`를 내고, 이 값은 모든 화면에서 계산됩니다. 바로 위 12줄의 등급 이름은 기본값 「일반」으로 넘어가는 것과 다릅니다. `set_tier`가 basic · gold만 받으므로 지금은 닿지 않는 경로입니다. | P4와 완료 조건의 위반은 아니며, 견고성에 관한 판단 사항입니다. | 필요하면 알 수 없는 등급을 `basic`으로 정규화합니다. |
