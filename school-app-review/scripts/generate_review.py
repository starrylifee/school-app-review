"""Create an editable HWPX and printable PDF from one school-app review record."""
import argparse
import json
import os
from pathlib import Path
from uuid import uuid4
import re

from review_output import write_hwpx, write_pdf

SOURCE = "https://www.moe.go.kr/boardCnts/viewRenew.do?boardID=294&boardSeq=105007&lev=0&m=020"
MISSING = "미확인"
BLANK = "________________________________________________________"
RESULTS = ("미확인", "충족", "미충족", "보완 필요", "해당 없음")
CRITERIA = {
    "1-1": ("최소처리", "수업 목적을 달성하는 데 꼭 필요한 학생 정보만 받는가?"),
    "1-2": ("이용 목적", "수집하는 항목의 목적과 쓰임을 이용자가 알 수 있는가?"),
    "1-3": ("항목과 보유기간", "실제 수집 항목과 보유기간이 처리방침에 나타나는가?"),
    "2-1": ("안전조치", "저장 위치와 접근 권한에 맞는 안전조치를 설명하고 확인할 수 있는가?"),
    "3-1": ("이용자 권리", "열람·정정·삭제·처리정지를 요구하는 방법을 이용자가 찾을 수 있는가?"),
    "4-1": ("만 14세 미만 아동", "아동 정보 처리 여부와 적용되는 법정대리인 동의 등 보호 절차를 확인했는가?"),
    "5-1": ("보호책임자", "개인정보 보호책임자에 관한 정보와 연락할 방법을 찾을 수 있는가?"),
    "5-2": ("제3자 제공", "제3자에게 정보를 제공하는지 확인하고, 해당하면 제공 내용을 안내하는가?"),
    "5-3": ("처리 위탁", "처리를 맡기는 곳이 있는지 확인하고, 해당하면 위탁 관계를 안내하는가?"),
}
APP = {"name", "version", "purpose", "users", "deployment", "review_date"}
SCOPE = {"decision", "reason", "selection_reason"}
FLOW = {"input", "storage", "transfer", "deletion"}
CHECK = {"id", "question", "method", "evidence", "result", "action"}


def string(value, key):
    if not isinstance(value, str) or any(ord(c) < 32 and c not in "\n\t\r" for c in value):
        raise ValueError(f"{key}에는 글을 입력하세요.")
    if re.search(r"[\ud800-\udfff\ufffe\uffff]", value):
        raise ValueError(f"{key}에 문서에 쓸 수 없는 문자가 있습니다.")
    return value.strip()


def record(value, allowed, where):
    if not isinstance(value, dict):
        raise ValueError(f"{where}은 JSON 객체여야 합니다.")
    unknown = set(value) - allowed
    if unknown:
        raise ValueError(f"{where}에 알 수 없는 키가 있습니다: {', '.join(sorted(unknown))}")
    return {key: string(item, f"{where}.{key}") for key, item in value.items()}


def load_record(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    allowed = {"app", "scope", "data_flow", "checks", "sources", "decision"}
    if not isinstance(data, dict) or set(data) - allowed:
        raise ValueError("최상위 JSON 객체와 키를 review.schema.json에서 확인하세요.")
    app = record(data.get("app"), APP, "app")
    if not app.get("name") or not app.get("version"):
        raise ValueError("app.name과 app.version을 입력하세요.")
    scope = record(data.get("scope", {}), SCOPE, "scope")
    flow = record(data.get("data_flow", {}), FLOW, "data_flow")
    if not isinstance(data.get("checks", []), list) or not isinstance(data.get("sources", []), list):
        raise ValueError("checks와 sources는 배열이어야 합니다.")
    checks = {}
    for idx, raw in enumerate(data.get("checks", []), 1):
        item = record(raw, CHECK, f"checks[{idx}]")
        cid = item.get("id")
        if not cid or cid in checks or (cid not in CRITERIA and not item.get("question")):
            raise ValueError(f"점검 {idx}: 고유한 id와 직접 추가할 문항의 question이 필요합니다.")
        result = item.get("result", MISSING)
        if result not in RESULTS:
            raise ValueError(f"{cid} 결과는 {', '.join(RESULTS)} 중 하나여야 합니다.")
        if result != MISSING and not item.get("evidence"):
            raise ValueError(f"{cid}: '{result}' 판정의 근거를 evidence에 기록하세요.")
        checks[cid] = item
    sources = [string(v, "sources") for v in data.get("sources", [])]
    return app, scope, flow, checks, sources, string(data.get("decision", ""), "decision")


def field(label, value):
    return ("body", f"{label}    {value or MISSING}")


def make_pages(app, scope, flow, checks, sources, decision):
    cover = [
        ("title", "학습지원 소프트웨어 선정 검토서"), ("section", app["name"]),
        ("note", "학교운영위원회 심의 준비용 · 앱별 점검 기록"), ("space", ""),
        field("검토 버전", app["version"]), field("검토일", app.get("review_date")),
        field("사용 대상", app.get("users")), field("수업 목적", app.get("purpose")),
        field("실행·배포 방식", app.get("deployment")), ("space", ""),
        ("label", "검토 범위"), field("대상 여부 검토", scope.get("decision")),
        field("판단 근거", scope.get("reason")), field("선정 이유", scope.get("selection_reason")),
        ("space", ""), ("note", "학교명  ____________________      작성자  ____________________"),
        ("note", "학교는 실제 사용할 버전과 사용 방법을 기준으로 검토합니다. 확인되지 않은 항목은 '미확인'으로 남기고 보완할 자료를 적습니다."),
    ]
    data_page = [("section", "실제 사용과 데이터 흐름"), ("note", "수업에서 학생이 쓰는 버전을 기준으로 기능, 설정, 정책 및 시험 결과를 대조합니다.")]
    for key, title in [("input", "입력 · 어떤 정보를 받는가"), ("storage", "저장 · 어디에 언제까지 남는가"), ("transfer", "전송 · 어떤 곳에 어떤 값이 가는가"), ("deletion", "삭제 · 언제 어떻게 없애는가")]:
        data_page.extend([("label", title), ("body", flow.get(key) or MISSING)])
    data_page.extend([("label", "근거 자료"), ("note", "파일 버전, 안내문 항목, 코드 위치, 시험한 날짜·화면 등을 기록합니다.")])
    data_page.extend(("body", src) for src in sources if src)
    if not any(sources):
        data_page.append(("body", BLANK))
    pages = [cover, data_page]
    for start in range(0, len(CRITERIA), 3):
        keys = list(CRITERIA)[start:start + 3]
        page = [("section", "필수기준 점검"), ("note", f"문항 {keys[0]} ~ {keys[-1]}   |   결과 선택 · {' / '.join(RESULTS)}")]
        for cid in keys:
            category, prompt = CRITERIA[cid]
            page.extend(check_block(cid, category, prompt, checks.get(cid, {})))
        pages.append(page)
    extra = [(cid, item) for cid, item in checks.items() if cid not in CRITERIA]
    for start in range(0, len(extra), 3):
        page = [("section", "우리 앱에 더할 점검")]
        for cid, item in extra[start:start + 3]:
            page.extend(check_block(cid, "앱별 점검", item["question"], item, custom=True))
        pages.append(page)
    pages.append([
        ("section", "종합 의견과 확인"), ("label", "학교의 검토 의견"), ("body", decision or BLANK),
        ("label", "보완 후 다시 확인할 내용"), ("body", BLANK),
        ("label", "심의·선정 기록"), ("note", "의견 수렴과 선정기준 확인 결과, 안건 상정 여부, 심의 결과 및 최종 선정 기록을 학교 절차에 따라 작성합니다."),
        field("안건 또는 기록 번호", "________________________"),
        field("확인일", "________________________"), ("body", "검토자 ____________________ (서명)"),
        ("body", "확인자 ____________________ (서명)"), ("space", ""),
        ("label", "참고한 선정기준"), ("body", "교육부 「학습지원 소프트웨어 선정기준 및 가이드라인」"),
        ("note", SOURCE), ("note", "해당 없음의 사유와 근거는 해당 문항에 함께 남깁니다. 확정 의견 및 서명은 학교 담당자가 작성합니다."),
    ])
    return pages


def check_block(cid, label, prompt, item, custom=False):
    lines = [("label", f"{cid}   {label}"), ("body", prompt)]
    if not custom and item.get("question"):
        lines.append(field("내 앱의 질문", item["question"]))
    lines.extend([field("확인 방법", item.get("method")), field("근거", item.get("evidence")),
                  field("확인 결과", item.get("result", MISSING)), field("보완·후속 확인", item.get("action") or "________________________")])
    return lines


def generate(args):
    if not args.stem.strip() or args.stem in (".", "..") or re.search(r'[/\\<>:"|?*\x00-\x1f]', args.stem):
        raise ValueError("--stem에는 폴더를 제외한 파일 이름만 입력하세요.")
    pages = make_pages(*load_record(args.input))
    args.out_dir.mkdir(exist_ok=True, parents=True)
    targets = [args.out_dir / (args.stem + suffix) for suffix in (".hwpx", ".pdf")]
    # New files must inherit the output folder's permissions. On Windows, moving a
    # file out of a private TemporaryDirectory keeps that directory's limited ACL.
    token = uuid4().hex
    draft = [args.out_dir / (f".{token}" + target.suffix) for target in targets]
    created = []
    reserved = []
    try:
        for staged in draft:
            with staged.open("xb"):
                pass
            created.append(staged)
        write_hwpx(draft[0], pages)
        write_pdf(draft[1], pages, args.font)
        for target in targets:
            with target.open("xb"):
                pass
            reserved.append(target)
        for ready, target in zip(draft, targets):
            os.replace(ready, target)
    except BaseException:
        for target in reserved:
            target.unlink(missing_ok=True)
        raise
    finally:
        for staged in created:
            staged.unlink(missing_ok=True)
    return targets


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path, help="UTF-8 JSON 검토 기록")
    cli.add_argument("--out-dir", type=Path, required=True, help="새 HWPX와 PDF를 둘 디렉터리")
    cli.add_argument("--stem", default="school-app-review", help="확장자를 제외한 파일명")
    cli.add_argument("--font", type=Path, help="PDF에 사용할 한글 TrueType 글꼴(.ttf 또는 TrueType .ttc)")
    try:
        for target in generate(cli.parse_args()):
            print(target)
    except FileExistsError as exc:
        cli.exit(2, f"출력 파일이 이미 있습니다. 다른 --stem 또는 --out-dir을 쓰세요: {exc.filename}\n")
    except (OSError, ValueError, ImportError) as exc:
        cli.exit(2, f"생성하지 못했습니다: {exc}\n")


if __name__ == "__main__":
    main()