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
