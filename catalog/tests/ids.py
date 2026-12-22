"""기능 · 테스트 ID 검사(공통): notes/FEATURE_MAP.md의 표와 테스트 주석을 대조한다(CLAUDE.md 「고유 ID」)."""

import ast
import re
from importlib import import_module
from pathlib import Path

from django.conf import settings

MAP_PATH = Path(settings.BASE_DIR) / "notes" / "FEATURE_MAP.md"
DOMAINS = "CATALOG|PRICING|PICKUP|COMMON"
FEATURE_ID = re.compile(rf"F-({DOMAINS})-(\d{{3}})")
TEST_ID = re.compile(rf"T-({DOMAINS})-(\d{{3}})-(FUNC|REG|INT|PERF)-\d{{3}}")
TEST_ENTRY = re.compile(r"`([^`]+)` → `([^`]+)`")


def read_map(text):
    """매핑 표를 [(기능 ID, [(테스트 ID, 라벨)], 테스트 칸에서 읽지 못한 조각)]으로 읽는다."""
    rows = []
    for line in text.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not line.startswith("|") or len(cells) != 5 or cells[0] == "기능 ID" or set(cells[0]) <= {"-", ":"}:
            continue
        entries, unread = [], []
        for part in filter(None, (p.strip() for p in cells[3].split("<br>"))):
            match = TEST_ENTRY.fullmatch(part)
            if match:
                entries.append(match.groups())
            else:
                unread.append(part)
        rows.append((cells[0], entries, unread))
    return rows


def format_errors(rows):
    """ID 형식 · 중복, 테스트 ID의 DOMAIN · 번호가 그 행의 기능 ID와 같은지."""
    errors, seen = [], set()
    for feature_id, entries, unread in rows:
        feature = FEATURE_ID.fullmatch(feature_id)
        if not feature:
            errors.append(f"기능 ID 형식: {feature_id}")
        if feature_id in seen:
            errors.append(f"ID 중복: {feature_id}")
        seen.add(feature_id)
        errors += [f"테스트 칸 형식({feature_id}): {part}" for part in unread]
        for test_id, _ in entries:
            test = TEST_ID.fullmatch(test_id)
            if not test:
                errors.append(f"테스트 ID 형식: {test_id}")
            elif feature and test.group(1, 2) != feature.group(1, 2):
                errors.append(f"기능 ID와 다름: {feature_id} ↔ {test_id}")
            if test_id in seen:
                errors.append(f"ID 중복: {test_id}")
            seen.add(test_id)
    return errors


def missing_labels(rows, domains):
    """domains의 행에 적은 테스트 라벨(모듈.클래스.메서드) 가운데 실제로 없는 것."""
    errors = []
    for feature_id, entries, _ in rows:
        if not any(feature_id.startswith(f"F-{domain}-") for domain in domains):
            continue
        for test_id, label in entries:
            try:
                module, class_name, method = label.rsplit(".", 2)
                getattr(getattr(import_module(module), class_name), method)
            except (ValueError, ImportError, AttributeError):
                errors.append(f"없는 테스트: {test_id} → {label}")
    return errors


def commented_ids(source, module):
    """테스트 바로 위 주석 끝에 적은 {(라벨, 테스트 ID)}."""
    lines = source.splitlines()
    found = set()
    for cls in ast.parse(source).body:
        if not isinstance(cls, ast.ClassDef):
            continue
        for func in cls.body:
            if not isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)) or not func.name.startswith("test_"):
                continue
            first = min([func.lineno] + [d.lineno for d in func.decorator_list])
            above = lines[first - 2].strip()
            if above.startswith("#"):
                last = above.split("·")[-1].strip()
                if last.startswith("T-"):
                    found.add((f"{module}.{cls.name}.{func.name}", last))
    return found


def comment_errors(rows, sources, prefixes):
    """매핑 ↔ 주석 양방향 대조. sources: {모듈: 소스}, prefixes: 대조할 라벨의 앞머리."""
    mapped = {(label, test_id) for _, entries, _ in rows for test_id, label in entries if label.startswith(prefixes)}
    commented = set().union(*(commented_ids(source, module) for module, source in sources.items()))
    errors = [f"주석에 없음: {test_id} → {label}" for label, test_id in sorted(mapped - commented)]
    errors += [f"매핑에 없음: {test_id} → {label}" for label, test_id in sorted(commented - mapped)]
    return errors


def app_errors(app, domains):
    """앱 하나의 검사: 형식 · 중복은 표 전체, 라벨은 domains의 행, 주석은 test_2_* · test_3_* 파일."""
    rows = read_map(MAP_PATH.read_text(encoding="utf-8"))
    if not rows:
        return [f"매핑 표를 읽지 못함: {MAP_PATH.name}"]
    folder = Path(settings.BASE_DIR) / app / "tests"
    sources = {f"{app}.tests.{f.stem}": f.read_text(encoding="utf-8") for f in sorted(folder.glob("test_[23]_*.py"))}
    prefixes = (f"{app}.tests.test_2_", f"{app}.tests.test_3_")
    return format_errors(rows) + missing_labels(rows, domains) + comment_errors(rows, sources, prefixes)
