# -*- coding: utf-8 -*-
"""최종 Excel 결과물 생성 — 사용자 기존 자금계획 양식으로 고정.

시트 구성(앞 8개는 기존 파일과 동일한 배치, 뒤 4개는 지출 자동화용 추가):
  요약 / 업데이트운영 / 4주일별계획 / 13주주별계획 / 정기지출분석
  / 주간계좌_붙여넣기 / 계좌내역통합_RAW / 설정및분류
  / 팀지출계획_통합 / 예정실제대조 / 확인필요 / 카드결제기준

기존 양식 규칙: 제목 A2, 설명 A3, 표 머리글 5행(RAW 시트는 1행),
자료는 6행(RAW 2행)부터. 확인필요 목록은 별도 파일로도 저장한다.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from common import (CONFIDENTIAL_MASK, RECURRING_BULK_CELL, save_workbook,
                    RECURRING_BULK_KEEP, RECURRING_CAT_NAME_COL,
                    RECURRING_CAT_PICK_COL, RECURRING_NATURE_DISPLAY)

EXPECTED_SHEETS = ["요약", "업데이트운영", "4주일별계획", "13주주별계획",
                   "정기지출분석", "주간계좌_붙여넣기", "계좌내역통합_RAW",
                   "설정및분류", "팀지출계획_통합", "예정실제대조",
                   "확인필요", "카드결제기준"]

_FONT = "맑은 고딕"
_HEADER_FILL = PatternFill("solid", start_color="1F4E79")
_HEADER_FONT = Font(name=_FONT, color="FFFFFF", bold=True, size=10)
_TITLE_FONT = Font(name=_FONT, bold=True, size=13, color="1F4E79")
_NOTE_FONT = Font(name=_FONT, size=9, color="808080")
_BODY_FONT = Font(name=_FONT, size=10)
_LABEL_FILL = PatternFill("solid", start_color="EAF1F8")
_THIN = Side(style="thin", color="D9D9D9")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_FILL_SHORTAGE = PatternFill("solid", start_color="FFC7CE")
_FILL_WARN = PatternFill("solid", start_color="FFEB9C")
_FILL_DUP = PatternFill("solid", start_color="EFEFEF")
_MONEY = "#,##0"
_DATE = "yyyy-mm-dd"

_STATE_FILLS = {"자금부족": _FILL_SHORTAGE, "주의": _FILL_WARN,
                "중복제외": _FILL_DUP, "수동확인필요": _FILL_WARN,
                "계획없는출금": _FILL_WARN, "확인필요": _FILL_WARN}

_CONFIDENCE_LABEL = {"상": "높음", "중": "중간", "하": "낮음"}

# 주말·공휴일 날짜는 어느 시트에서든 붉은 글자로 (2026-09-20 사용자 요청)
RED_DATE_FONT = Font(name=_FONT, size=10, color="C00000")


def is_offday(d, holidays=None) -> bool:
    """주말(토·일) 또는 공휴일이면 참 — 날짜 붉은 글자 표시용."""
    return d.weekday() >= 5 or bool(holidays and d in holidays)


def _title(ws, title: str, note: str = "") -> None:
    cell = ws.cell(row=2, column=1, value=title)
    cell.font = _TITLE_FONT
    if note:
        ws.cell(row=3, column=1, value=note).font = _NOTE_FONT


def _write_table(ws, columns: list[tuple], rows: list[dict],
                 start_row: int = 5, state_key: str | None = None,
                 holidays: dict | None = None) -> None:
    """columns: (헤더, dict키, 폭, 형식). 형식: text/money/date/int"""
    for c, (header, _key, width, _kind) in enumerate(columns, start=1):
        cell = ws.cell(row=start_row, column=c, value=header)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = _BORDER
        ws.column_dimensions[get_column_letter(c)].width = width
    for r, row in enumerate(rows, start=start_row + 1):
        fill = None
        if state_key:
            fill = _STATE_FILLS.get(str(row.get(state_key, "")))
        for c, (_header, key, _width, kind) in enumerate(columns, start=1):
            value = row.get(key)
            if isinstance(value, datetime):
                value = value.strftime("%Y-%m-%d %H:%M:%S")
            cell = ws.cell(row=r, column=c, value=value)
            cell.border = _BORDER
            cell.font = _BODY_FONT
            if kind == "money":
                cell.number_format = _MONEY
            elif kind == "date" and isinstance(value, date):
                cell.number_format = _DATE
                if is_offday(value, holidays):
                    cell.font = RED_DATE_FONT
            elif kind == "int":
                cell.number_format = "0"
            if fill is not None:
                cell.fill = fill
    ws.freeze_panes = ws.cell(row=start_row + 1, column=1)


def _kv(ws, r: int, label, value, money=False):
    lab = ws.cell(row=r, column=1, value=label)
    lab.font = Font(name=_FONT, bold=True, size=10)
    lab.fill = _LABEL_FILL
    lab.border = _BORDER
    cell = ws.cell(row=r, column=2, value=value)
    cell.font = _BODY_FONT
    cell.border = _BORDER
    if money and isinstance(value, (int, float)):
        cell.number_format = _MONEY
    if isinstance(value, date) and not isinstance(value, datetime):
        cell.number_format = _DATE
    return r + 1


# ---------------------------------------------------------------------------
# 시트 1: 요약 (기존 양식 배치)
# ---------------------------------------------------------------------------

def _sheet_summary(ws, report: dict) -> None:
    meta = report["meta"]
    forecast = report["forecast"]
    scenario = forecast.get("scenario", {})
    stats = report.get("history_stats", {})

    for col, width in (("A", 26), ("B", 16), ("C", 3), ("D", 18),
                       ("E", 14), ("F", 14)):
        ws.column_dimensions[col].width = width
    _title(ws, f"{meta.get('company', '')} 자금계획",
           f"기준일 {meta.get('base_date')} · 최종 실행 {meta.get('run_at', '')}"
           f" · 실행 주차 {meta.get('week_key', '')}")

    # 왼쪽: 항목/금액
    h1 = ws.cell(row=5, column=1, value="항목")
    h2 = ws.cell(row=5, column=2, value="금액")
    for h in (h1, h2):
        h.fill = _HEADER_FILL
        h.font = _HEADER_FONT
        h.border = _BORDER
    r = 6
    r = _kv(ws, r, "현재 계좌잔액", report.get("total_balance"), money=True)
    r = _kv(ws, r, "6개월 외부입금", stats.get("외부입금"), money=True)
    r = _kv(ws, r, "6개월 외부출금", stats.get("외부출금"), money=True)
    r = _kv(ws, r, "온라인매출 입금(6개월)", stats.get("온라인입금"), money=True)
    r = _kv(ws, r, "최근 12주 주평균 온라인입금",
            stats.get("주평균온라인"), money=True)

    # 오른쪽: 계좌별 최신 잔액
    for c, h in ((4, "계좌"), (5, "최종 거래일"), (6, "잔액")):
        cell = ws.cell(row=5, column=c, value=h)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.border = _BORDER
    rr = 6
    last_dates = report.get("account_last_dates", {})
    for key, amount in sorted(report.get("balances", {}).items()):
        ws.cell(row=rr, column=4,
                value=report.get("account_labels", {}).get(key, " ".join(
                    str(k) for k in key))).border = _BORDER
        d = ws.cell(row=rr, column=5, value=last_dates.get(key))
        d.number_format = _DATE
        d.border = _BORDER
        a = ws.cell(row=rr, column=6, value=amount)
        a.number_format = _MONEY
        a.border = _BORDER
        for c in (4, 5, 6):
            ws.cell(row=rr, column=c).font = _BODY_FONT
        rr += 1

    # 계획 설정 블록
    r = max(r, rr) + 1
    ws.cell(row=r, column=1, value="계획 설정").font = Font(
        name=_FONT, bold=True, size=11, color="1F4E79")
    ws.cell(row=r, column=4, value="사용 방법").font = Font(
        name=_FONT, bold=True, size=11, color="1F4E79")
    guide = [
        "1. 매주 월요일 오전까지 은행 최근 14일 내역을",
        "   02_은행거래내역 폴더에 넣으면 자동 반영됩니다.",
        "2. 팀 지출계획은 금요일까지 01·02 폴더에 저장하면",
        "   월요일 09:10 자동 취합됩니다.",
        "3. 확인필요 시트의 항목만 검토하면 됩니다.",
    ]
    for i, line in enumerate(guide):
        ws.cell(row=r + 1 + i, column=4, value=line).font = _NOTE_FONT
    r += 1
    r = _kv(ws, r, "입금 예측 반영률",
            f"{int(round(forecast.get('rate', 0) * 100))}%")
    r = _kv(ws, r, "4주 예상 기말잔액", scenario.get("4주 기말잔액"), money=True)
    r = _kv(ws, r, "4주 최저 예상잔액", scenario.get("4주 최저잔액"), money=True)
    r = _kv(ws, r, "4주 최저잔액 예상일", scenario.get("4주 최저잔액일"))
    r = _kv(ws, r, "13주 예상 기말잔액", scenario.get("13주 기말잔액"),
            money=True)
    r = _kv(ws, r, "향후 4주 확정지출", report.get("next4w_confirmed_out"),
            money=True)
    r = _kv(ws, r, "카드 결제 예정액(4주)", report.get("card_due_4w"),
            money=True)
    r = _kv(ws, r, "자금부족 예상일", scenario.get("자금부족 예상일") or "없음")
    r = _kv(ws, r, "확인필요 건수", len(report.get("issues", [])))
    r = _kv(ws, r, "자료 미제출 팀",
            ", ".join(report.get("missing_teams", [])) or "없음")
    note = scenario.get("안내", "")
    if note:
        cell = ws.cell(row=r + 1, column=1, value=note)
        cell.font = Font(name=_FONT, size=10, bold=True,
                         color="9C0006" if "부족" in note else "1F4E79")

    # 반영률 시나리오
    r += 3
    ws.cell(row=r, column=1, value="입금 반영률 시나리오").font = Font(
        name=_FONT, bold=True, size=11, color="1F4E79")
    r += 1
    headers = ["반영률", "4주 기말잔액", "4주 최저잔액", "13주 기말잔액",
               "자금부족 예상일"]
    for c, h in enumerate(headers, start=1):
        cell = ws.cell(row=r, column=c, value=h)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.border = _BORDER
    for rate, sc in sorted(report["forecast"].get("rate_scenarios", {}).items()):
        r += 1
        values = [f"{int(round(rate * 100))}%", sc.get("4주 기말잔액"),
                  sc.get("4주 최저잔액"), sc.get("13주 기말잔액"),
                  sc.get("자금부족 예상일") or "없음"]
        for c, v in enumerate(values, start=1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.border = _BORDER
            cell.font = _BODY_FONT
            if isinstance(v, (int, float)):
                cell.number_format = _MONEY
            if isinstance(v, date):
                cell.number_format = _DATE


# ---------------------------------------------------------------------------
# 시트 2: 업데이트운영
# ---------------------------------------------------------------------------

_OPERATION_ROWS = [
    ("업로드 주기", "주 1회. 월요일 오전 9시 전까지 최근 14일 내역 저장"),
    ("업로드 장소", "자금계획_자동화\\02_은행거래내역 폴더 (은행 구분 없이)"),
    ("권장 파일형식", "은행에서 내려받은 XLS·XLSX·CSV 원본 그대로"),
    ("지양할 형식", "PDF·사진·화면 캡처는 인식 불가"),
    ("파일명", "은행이 만들어 준 원래 파일명 그대로 사용 가능"),
    ("팀 지출계획", "매주 금요일까지 01_지출계획 폴더에 취합 파일로 저장"),
    ("자동 실행", "매주 월요일 09:10 자동 실행. PC가 꺼져 있었으면 켠 뒤 자동 보완"),
    ("수동 실행", "트레이 아이콘 → '지금 실행' 또는 '변경자료 반영'"),
    ("결과물", "04_결과 폴더에 이 양식의 최신본이 생성됨(기존 파일은 보존)"),
    ("직접 입력 금지", "거래내역을 복사·붙여넣지 않습니다. 파일 저장만 하면 됩니다"),
]

_OPERATION_STEPS = [
    ("1. 파일 인식", "은행별 머리글과 데이터 시작행 자동 탐지", "은행·계좌"),
    ("2. 거래 표준화", "거래일시·입출금·잔액·적요 통일", "표준 14개 항목"),
    ("3. 중복 제거", "기존 거래와 신규 거래 비교", "은행+거래일+금액+잔액(+일시)"),
    ("4. 자동 분류", "매출·내부이체·세금·보험·카드 등", "적요·상대방 키워드"),
    ("5. 지출 취합", "팀 지출계획 요청ID 기준 변경·취소 반영", "요청ID·최종수정일"),
    ("6. 대조", "지급예정 ↔ 실제출금 자동 대조", "금액·거래처·일자·방법"),
    ("7. 계획 갱신", "최근 12주 패턴 × 반영률로 4주·13주 전망", "반영률 설정"),
]


def _sheet_operations(ws) -> None:
    for col, width in (("A", 16), ("B", 52), ("C", 3), ("D", 16),
                       ("E", 38), ("F", 30)):
        ws.column_dimensions[col].width = width
    _title(ws, "계좌·지출 업데이트 운영 기준",
           "6개월 자료는 최초 1회만 필요. 이후는 최근 14일 파일만 넣으면 "
           "자동으로 이어붙습니다.")
    for c, h in ((1, "항목"), (2, "권장 운영 기준"), (4, "처리단계"),
                 (5, "자동 처리 내용"), (6, "판정 기준")):
        cell = ws.cell(row=5, column=c, value=h)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.border = _BORDER
    for i, (label, desc) in enumerate(_OPERATION_ROWS, start=6):
        ws.cell(row=i, column=1, value=label).font = Font(
            name=_FONT, bold=True, size=10)
        ws.cell(row=i, column=1).fill = _LABEL_FILL
        ws.cell(row=i, column=1).border = _BORDER
        ws.cell(row=i, column=2, value=desc).font = _BODY_FONT
        ws.cell(row=i, column=2).border = _BORDER
    for i, (step, desc, key) in enumerate(_OPERATION_STEPS, start=6):
        for c, v in ((4, step), (5, desc), (6, key)):
            cell = ws.cell(row=i, column=c, value=v)
            cell.font = _BODY_FONT
            cell.border = _BORDER


# ---------------------------------------------------------------------------
# 시트 3·4: 4주 일별 / 13주 주별 (기존 열 배치)
# ---------------------------------------------------------------------------

_DAILY_COLUMNS = [
    ("일자", "일자", 12, "date"), ("요일", "요일", 6, "text"),
    ("온라인 예상입금", "온라인 예상입금", 14, "money"),
    ("확정·기타입금", "확정·기타입금", 13, "money"),
    ("송금예정", "팀별 송금예정", 13, "money"),
    ("카드결제", "카드결제", 12, "money"),
    ("조정·추정 지출", "_기타지출합", 12, "money"),
    ("순현금흐름", "순현금흐름", 13, "money"),
    ("기초잔액", "기초잔액", 14, "money"),
    ("기말잔액", "기말잔액", 14, "money"),
    ("비고", "_비고", 22, "text"),
]

_WEEKLY_COLUMNS = [
    ("주차", "주차", 8, "text"), ("기간", "기간", 24, "text"),
    ("온라인 예상입금", "온라인입금", 14, "money"),
    ("확정·기타입금", "확정기타입금", 13, "money"),
    ("송금예정", "송금예정", 13, "money"),
    ("카드결제", "카드결제", 12, "money"),
    ("조정·추정 지출", "_기타지출합", 12, "money"),
    ("추가 주간조정", "_주간조정", 12, "money"),
    ("순현금흐름", "순현금흐름", 13, "money"),
    ("기말잔액", "기말잔액", 14, "money"),
    ("상태", "상태", 9, "text"),
]


def _daily_display(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        d = dict(r)
        d["_기타지출합"] = (r.get("자동이체") or 0) + (r.get("기타지출") or 0)
        note = r.get("비고") or ""
        if r.get("상태") in ("자금부족", "주의"):
            note = (f"⚠ {r['상태']}" + ("; " + note if note else ""))
        d["_비고"] = note
        out.append(d)
    return out


def _weekly_display(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        d = dict(r)
        d["_기타지출합"] = (r.get("자동이체") or 0) + (r.get("기타지출") or 0)
        d["_주간조정"] = 0
        out.append(d)
    return out


# ---------------------------------------------------------------------------
# 시트 5: 정기지출분석 (기존 열 배치, 신뢰도 높음/중간/낮음)
# ---------------------------------------------------------------------------

_RECURRING_COLUMNS = [
    ("은행", "은행", 10, "text"), ("정기지출명", "정기지출명", 20, "text"),
    ("분류", "분류", 16, "text"), ("발생개월수", "발생개월수", 10, "int"),
    ("거래건수", "거래건수", 9, "int"),
    ("평균 월지출", "평균 월지출", 14, "money"),
    ("최소 월지출", "최소 월지출", 14, "money"),
    ("최대 월지출", "최대 월지출", 14, "money"),
    ("대표 지급일", "_지급일표시", 14, "text"),
    ("신뢰도", "_신뢰도표시", 8, "text"),
    ("성격", "성격", 8, "text"),
]


def _recurring_display(items: list[dict]) -> list[dict]:
    out = []
    for it in items:
        d = dict(it)
        d["_지급일표시"] = f"매월 {it.get('대표 지급일')}일 전후"
        d["_신뢰도표시"] = _CONFIDENCE_LABEL.get(it.get("신뢰도"),
                                            it.get("신뢰도"))
        if not d.get("분류"):
            d["분류"] = "성격확인필요"
        d["성격"] = RECURRING_NATURE_DISPLAY.get(
            d.get("성격") or "정기", d.get("성격") or "정기")
        out.append(d)
    return out


def _recurring_categories(items: list[dict]) -> list[tuple[str, str]]:
    """(분류, 현재 성격) 목록 — 등장 순서, 중복 제거.

    분류 안 행들의 성격이 모두 같으면 그 표시값(정기/비정기/제외),
    섞여 있으면 '혼합'. N열에 이 현재값을 그대로 보여줘, 지난번에
    적용한 상태가 다음 실행에도 유지되어 보이게 한다.
    """
    order: list[str] = []
    natures: dict[str, set] = {}
    for it in items:
        cat = str(it.get("분류") or "").strip() or "성격확인필요"
        if cat not in natures:
            order.append(cat)
            natures[cat] = set()
        nat = it.get("성격") or "정기"
        natures[cat].add(RECURRING_NATURE_DISPLAY.get(nat, nat))
    return [(cat,
             next(iter(natures[cat])) if len(natures[cat]) == 1 else "혼합")
            for cat in order]


def add_recurring_controls(ws, last_row: int,
                           categories: list[str] | None = None) -> None:
    """정기지출분석 시트에 필터·성격 드롭다운·일괄 변경 컨트롤을 단다.

    머리글 5행 / 자료 6행~ / 성격 K열 / 분류별 일괄 M·N열 배치 전제.
    적용 우선순위: K4 전체 일괄 > 분류별 일괄(N열) > 개별 행(K열).
    """
    from openpyxl.cell.cell import MergedCell
    from openpyxl.worksheet.datavalidation import DataValidation

    last_row = max(last_row, 6)
    ws.auto_filter.ref = f"A5:K{last_row}"

    nature_dv = DataValidation(type="list", formula1='"정기,비정기,제외"',
                               allow_blank=True)
    nature_dv.error = "'정기', '비정기', '제외'만 입력할 수 있습니다."
    nature_dv.showErrorMessage = True
    ws.add_data_validation(nature_dv)
    nature_dv.add(f"K6:K{last_row}")

    label = ws["J4"]
    if not isinstance(label, MergedCell):
        label.value = "성격 일괄 변경 →"
        label.font = Font(name=_FONT, bold=True, size=9, color="B36B00")
        label.alignment = Alignment(horizontal="right")
    bulk = ws[RECURRING_BULK_CELL]
    if not isinstance(bulk, MergedCell):
        bulk.value = RECURRING_BULK_KEEP
        bulk.fill = PatternFill("solid", start_color="FFF2CC")
        bulk.font = Font(name=_FONT, bold=True, size=10)
        bulk.alignment = Alignment(horizontal="center")
        choices = f"{RECURRING_BULK_KEEP},전체 정기,전체 비정기"
        bulk_dv = DataValidation(type="list", formula1=f'"{choices}"',
                                 allow_blank=True)
        bulk_dv.error = f"{choices} 중에서만 고를 수 있습니다."
        bulk_dv.showErrorMessage = True
        ws.add_data_validation(bulk_dv)
        bulk_dv.add(RECURRING_BULK_CELL)
        # 전체 일괄이 켜져 있으면 개별·분류별 선택이 무시됨을 실시간 경고
        warn = ws["L4"]
        if not isinstance(warn, MergedCell):
            warn.value = (f'=IF({RECURRING_BULK_CELL.replace("K", "$K$")}'
                          f'="{RECURRING_BULK_KEEP}","",'
                          '"← 전체 일괄이 켜져 있어 아래 개별·분류별 선택은 '
                          '무시됩니다. 지난 선택으로 되돌리려면 '
                          f'\'{RECURRING_BULK_KEEP}\'을 고르세요")')
            warn.font = Font(name=_FONT, bold=True, size=9, color="C00000")

    if not categories:
        return
    # 분류별 일괄 블록 (M·N열): N에는 그 분류의 '현재 성격'이 보이고,
    # 값을 바꾸면 분류 전체에 적용된다 (숨김 O열이 기준값 — N이 O와
    # 다를 때만 적용하므로, 그대로 두면 아무것도 바뀌지 않는다)
    m, n = RECURRING_CAT_NAME_COL, RECURRING_CAT_PICK_COL
    from common import RECURRING_CAT_BASE_COL
    for c, header in ((m, "분류별 일괄"), (n, "적용할 성격")):
        cell = ws.cell(row=5, column=c, value=header)
        if not isinstance(cell, MergedCell):
            cell.fill = _HEADER_FILL
            cell.font = _HEADER_FONT
            cell.alignment = Alignment(horizontal="center",
                                       vertical="center")
            cell.border = _BORDER
    ws.column_dimensions[get_column_letter(m)].width = 20
    ws.column_dimensions[get_column_letter(n)].width = 12
    ws.column_dimensions[get_column_letter(RECURRING_CAT_BASE_COL)]\
        .hidden = True
    cat_dv = DataValidation(type="list", formula1='"정기,비정기,제외"',
                            allow_blank=True)
    cat_dv.error = "정기, 비정기, 제외 중에서만 고를 수 있습니다."
    cat_dv.showErrorMessage = True
    ws.add_data_validation(cat_dv)
    for r, (cat, state) in enumerate(categories, start=6):
        name_cell = ws.cell(row=r, column=m, value=cat)
        if not isinstance(name_cell, MergedCell):
            name_cell.font = _BODY_FONT
            name_cell.border = _BORDER
        pick = ws.cell(row=r, column=n, value=state)
        if not isinstance(pick, MergedCell):
            pick.fill = PatternFill("solid", start_color="FFF2CC")
            pick.font = _BODY_FONT
            pick.alignment = Alignment(horizontal="center")
            pick.border = _BORDER
            cat_dv.add(pick.coordinate)
        ws.cell(row=r, column=RECURRING_CAT_BASE_COL, value=state)


# ---------------------------------------------------------------------------
# 시트 6: 주간계좌_붙여넣기 (안내로 유지)
# ---------------------------------------------------------------------------

def _sheet_paste(ws) -> None:
    ws.column_dimensions["A"].width = 90
    _title(ws, "주간 법인계좌 거래내역 — 이제 붙여넣기가 필요 없습니다")
    for i, line in enumerate([
        "은행에서 내려받은 파일(XLS·XLSX·CSV)을 그대로",
        "자금계획_자동화\\02_은행거래내역 폴더에 저장하면",
        "매주 월요일 09:10 자동으로 반영됩니다.",
        "",
        "이 시트에 거래내역을 붙여넣지 않아도 됩니다.",
        "즉시 반영이 필요하면 트레이 아이콘 → '지금 실행'을 누르세요.",
    ], start=5):
        ws.cell(row=i, column=1, value=line).font = _BODY_FONT


# ---------------------------------------------------------------------------
# 시트 7: 계좌내역통합_RAW (기존 14열, 머리글 1행)
# ---------------------------------------------------------------------------

_RAW_COLUMNS = [
    ("거래일시", "_일시표시", 17, "text"), ("거래일", "거래일", 12, "date"),
    ("은행", "은행", 9, "text"), ("계좌", "_계좌표시", 14, "text"),
    ("출금액", "출금액", 13, "money"), ("입금액", "입금액", 13, "money"),
    ("거래후잔액", "거래후잔액", 14, "money"),
    ("적요", "적요", 13, "text"),
    ("기재내용·상대방", "기재내용·상대방", 20, "text"),
    ("취급점", "취급점", 12, "text"), ("자동분류", "_분류표시", 14, "text"),
    ("내부이체", "_내부이체", 8, "text"),
    ("정기지출후보", "_정기후보", 10, "text"),
    ("현금유출입", "현금유출입", 13, "money"),
]

_BANK_SHORT = {"농협": "농협", "국민은행": "국민", "우리은행": "우리"}


def account_label(bank: str, account: str) -> str:
    import re
    digits = re.sub(r"\D", "", account or "")
    tail = digits[-6:] if digits else (account or "").strip()
    return f"{_BANK_SHORT.get(bank, bank)} {tail}".strip()


def _raw_display(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        if r.get("반영상태") == "중복제외":
            continue
        d = dict(r)
        dt = r.get("거래일시")
        d["_일시표시"] = dt.strftime("%Y-%m-%d %H:%M") if dt else ""
        d["_계좌표시"] = account_label(r.get("은행", ""), r.get("계좌", ""))
        cls = r.get("자동분류") or ""
        if r.get("내부이체"):
            cls = "계좌간이체"
        elif not cls:
            cls = "기타입금" if (r.get("입금액") or 0) > 0 else "기타지출"
        d["_분류표시"] = cls
        d["_내부이체"] = "Y" if r.get("내부이체") else "N"
        d["_정기후보"] = "Y" if r.get("정기지출후보") else "N"
        out.append(d)
    return out


# ---------------------------------------------------------------------------
# 시트 8: 설정및분류
# ---------------------------------------------------------------------------

_WEEKDAY_NAMES = ["월", "화", "수", "목", "금", "토", "일"]


def _sheet_config(ws, report: dict) -> None:
    for col, width in (("A", 9), ("B", 6), ("C", 24), ("D", 3),
                       ("E", 22), ("F", 56), ("G", 3), ("H", 12)):
        ws.column_dimensions[col].width = width
    _title(ws, "예측 설정 및 자동분류 기준",
           "자동분류 키워드는 00_프로그램\\classify_rules.json에서 수정할 수 "
           "있습니다.")
    for c, h in ((1, "요일번호"), (2, "요일"), (3, "최근 12주 온라인입금 일평균"),
                 (5, "분류"), (6, "대표 키워드"), (8, "반영률 선택값")):
        cell = ws.cell(row=5, column=c, value=h)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.border = _BORDER
    weekday_avg = report["forecast"].get("weekday_avg", {})
    for i in range(7):
        r = 6 + i
        ws.cell(row=r, column=1, value=i + 1).border = _BORDER
        ws.cell(row=r, column=2, value=_WEEKDAY_NAMES[i]).border = _BORDER
        cell = ws.cell(row=r, column=3, value=round(weekday_avg.get(i, 0)))
        cell.number_format = _MONEY
        cell.border = _BORDER
        for c in (1, 2, 3):
            ws.cell(row=r, column=c).font = _BODY_FONT

    rules = report.get("classify_rules", {})
    r = 6
    entries = [("내부이체(계좌간이체)",
                ", ".join(rules.get("internal_keywords", [])))]
    top = rules.get("top_withdrawal", {})
    if top:
        entries.append((f"급여 TOP출금({top.get('month_end_day', 25)}일 이후)",
                        ", ".join(top.get("키워드", []))))
    for rule in rules.get("rules", []):
        entries.append((rule.get("분류", ""),
                        ", ".join(rule.get("키워드", []))[:80]))
    for label, kw in entries:
        ws.cell(row=r, column=5, value=label).font = _BODY_FONT
        ws.cell(row=r, column=5).border = _BORDER
        ws.cell(row=r, column=6, value=kw).font = _BODY_FONT
        ws.cell(row=r, column=6).border = _BORDER
        r += 1

    for i, rate in enumerate(sorted(
            report["forecast"].get("rate_scenarios", {}))):
        cell = ws.cell(row=6 + i, column=8, value=rate)
        cell.number_format = "0.0"
        cell.border = _BORDER
        cell.font = _BODY_FONT


# ---------------------------------------------------------------------------
# 추가 시트: 팀지출계획_통합 / 예정실제대조 / 확인필요 / 카드결제기준
# ---------------------------------------------------------------------------

_PLAN_COLUMNS = [
    ("요청ID", "요청ID", 18, "text"), ("팀명", "팀명", 13, "text"),
    ("신청자", "신청자", 9, "text"),
    ("품의승인", "품의승인", 10, "text"),
    ("지급예정일", "지급예정일", 12, "date"),
    ("자금계획 반영일", "자금계획 반영일", 13, "date"),
    ("거래처", "거래처", 16, "text"), ("지출내용", "지출내용", 24, "text"),
    ("예상금액", "예상금액", 13, "money"),
    ("지급방법", "지급방법", 10, "text"), ("카드구분", "카드구분", 10, "text"),
    ("확정여부", "확정여부", 9, "text"), ("진행상태", "진행상태", 9, "text"),
    ("최종수정일", "최종수정일", 12, "date"),
    ("원본파일", "원본파일", 24, "text"),
    ("반영상태", "반영상태", 13, "text"), ("확인사항", "확인사항", 28, "text"),
]

_MATCH_COLUMNS = [
    ("요청ID", "요청ID", 18, "text"), ("팀명", "팀명", 13, "text"),
    ("거래처", "거래처", 18, "text"),
    ("예정금액", "예정금액", 13, "money"),
    ("실제금액", "실제금액", 13, "money"),
    ("차이금액", "차이금액", 13, "money"),
    ("지급예정일", "지급예정일", 12, "date"),
    ("실제출금일", "실제출금일", 12, "date"),
    ("은행", "은행", 10, "text"), ("대조결과", "대조결과", 13, "text"),
    ("비고", "비고", 28, "text"),
]

_ISSUE_COLUMNS = [
    ("구분", "구분", 18, "text"), ("팀명", "팀명", 13, "text"),
    ("은행", "은행", 10, "text"), ("요청ID", "요청ID", 18, "text"),
    ("일자", "일자", 11, "date"), ("내용", "내용", 42, "text"),
    ("금액", "금액", 13, "money"), ("원본파일", "원본파일", 24, "text"),
]

_CARD_COLUMNS = [
    ("카드구분", "카드구분", 12, "text"), ("카드사", "카드사", 12, "text"),
    ("결제일", "결제일", 8, "int"),
    ("이용기간 시작일", "이용기간 시작일", 14, "text"),
    ("이용기간 종료일", "이용기간 종료일", 14, "text"),
    ("출금계좌", "출금계좌", 18, "text"), ("사용여부", "사용여부", 8, "text"),
]


def _mask_match_rows(results: list[dict], unplanned: list[dict]) -> list[dict]:
    """대외비 대조 결과는 분류·총액만 노출한다."""
    display: list[dict] = []
    conf_groups: dict[tuple, dict] = {}
    for row in results:
        if not row.get("confidential"):
            display.append(row)
            continue
        category = row.get("_conf_category") or CONFIDENTIAL_MASK
        key = (category, row.get("대조결과"))
        g = conf_groups.setdefault(key, {
            "요청ID": CONFIDENTIAL_MASK, "팀명": "경영지원팀",
            "거래처": category, "예정금액": 0.0, "실제금액": 0.0,
            "차이금액": 0.0, "지급예정일": row.get("지급예정일"),
            "실제출금일": row.get("실제출금일"), "은행": row.get("은행"),
            "대조결과": row.get("대조결과"),
            "비고": f"{CONFIDENTIAL_MASK} 항목 합계", "건수": 0})
        g["예정금액"] += row.get("예정금액") or 0
        g["실제금액"] += row.get("실제금액") or 0
        g["차이금액"] += row.get("차이금액") or 0
        g["건수"] += 1
        g["비고"] = f"{CONFIDENTIAL_MASK} {g['건수']}건 합계"
    display.extend(conf_groups.values())
    display.extend(unplanned)
    return display


# ---------------------------------------------------------------------------
# 파일 생성
# ---------------------------------------------------------------------------

def create_report_workbook(report: dict, out_path: Path) -> Path:
    wb = Workbook()
    wb.remove(wb.active)

    _sheet_summary(wb.create_sheet("요약"), report)
    _sheet_operations(wb.create_sheet("업데이트운영"))

    ws = wb.create_sheet("4주일별계획")
    _title(ws, "향후 4주 일별 자금계획",
           f"온라인 예상입금은 최근 12주 요일평균 × 반영률 "
           f"{int(round(report['forecast'].get('rate', 0) * 100))}% 기준. "
           f"조정·추정 지출에는 자동이체와 주간조정·자동추정·확인지시 지출이 포함됩니다.")
    _write_table(ws, _DAILY_COLUMNS,
                 _daily_display(report["forecast"].get("daily", [])),
                 state_key="상태", holidays=report.get("holidays"))

    ws = wb.create_sheet("13주주별계획")
    _title(ws, "향후 13주 주별 자금계획",
           f"온라인 예상입금 반영률 "
           f"{int(round(report['forecast'].get('rate', 0) * 100))}%. "
           "1~4주는 일별계획 합산, 5주 이후는 팀계획·정기지출 추정 반영.")
    _write_table(ws, _WEEKLY_COLUMNS,
                 _weekly_display(report["forecast"].get("weekly", [])),
                 state_key="상태")

    ws = wb.create_sheet("정기지출분석")
    _title(ws, "월 정기지출 분석",
           "최근 6개월 중 4개월 이상 반복된 지출입니다. "
           "확인필요 항목은 자동 확정하지 않습니다.")
    _write_table(ws, _RECURRING_COLUMNS,
                 _recurring_display(report.get("recurring", [])))
    add_recurring_controls(ws, 5 + len(report.get("recurring", [])))

    _sheet_paste(wb.create_sheet("주간계좌_붙여넣기"))

    ws = wb.create_sheet("계좌내역통합_RAW")
    _write_table(ws, _RAW_COLUMNS, _raw_display(report.get("bank_rows", [])),
                 start_row=1, holidays=report.get("holidays"))

    _sheet_config(wb.create_sheet("설정및분류"), report)

    ws = wb.create_sheet("팀지출계획_통합")
    _title(ws, "팀 지출계획 통합",
           "요청ID 기준 최신자료만 반영. 대외비는 분류·총액만 표시됩니다.")
    _write_table(ws, _PLAN_COLUMNS, report.get("integrated_masked", []),
                 state_key="반영상태", holidays=report.get("holidays"))

    ws = wb.create_sheet("예정실제대조")
    _title(ws, "지급예정 ↔ 실제출금 대조",
           "불확실한 거래는 지급완료로 확정하지 않고 수동확인필요로 "
           "표시합니다.")
    match_rows = _mask_match_rows(report.get("match_results", []),
                                  report.get("unplanned", []))
    _write_table(ws, _MATCH_COLUMNS, match_rows, state_key="대조결과",
                 holidays=report.get("holidays"))

    ws = wb.create_sheet("확인필요")
    _title(ws, "확인필요 목록",
           "오류 건을 임의로 삭제하거나 0원으로 처리하지 않습니다.")
    _write_table(ws, _ISSUE_COLUMNS, report.get("issues", []),
                 holidays=report.get("holidays"))

    ws = wb.create_sheet("카드결제기준")
    _title(ws, "법인카드 결제일 기준",
           "실제 약정과 다르면 03_기준파일의 카드결제기준 시트를 수정하세요.")
    _write_table(ws, _CARD_COLUMNS, report.get("card_rules", []))

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    save_workbook(wb, out_path)
    wb.close()
    return out_path


REVIEW_SHEET = "확인필요"
# 정기지출 누락 의심 전용 확인 시트 (2026-09-23 사용자 요청:
# 정기지출은 결과파일에 넣지 않고, 누락 가능성만 따로 시트에서 확인)
RECURRING_MISSING_SHEET = "정기지출누락"
ISSUE_RECURRING_MISSING = "정기지출 누락 의심"
_REVIEW_CONFIRM_CELL = "B2"    # 예/아니오 드롭다운
_REVIEW_WEEK_CELL = "J2"       # 숨김: 주차 키
_REVIEW_SIG_CELL = "K2"        # 숨김: 입력자료 서명
_ACTION_COL = 9                # I: 처리 (정기지출 누락 → 계획에 반영 여부)
_ITEM_COL = 10                 # J(숨김): 정기지출명 (지시 대상 식별)
ACTION_INCLUDE = "계획에 반영"
ACTION_SKIP = "반영 안 함"
# 당일 지출·실제 차이 행의 처리 선택지 (2026-09-21 사용자 요청)
ISSUE_INTRADAY = "당일 지출·실제 차이"
ISSUE_UNPLANNED = "계획 없는 실제출금"
ACTION_KEEP = "지출 예정(유지)"
ACTION_HOLD = "보류(제외)"

# '계획 없는 실제출금' 처리 드롭다운의 기본 분류 후보 (2026-10-04 사용자
# 요청: 뭘 입력할지 모르겠다 → 드롭다운 + 안내). 여기에 classify_rules의
# 기존 분류(규칙·사용자분류)를 합쳐 숨김 열(L)에 쓰고 목록 참조한다.
# 목록에 없는 분류는 직접 입력해도 된다(입력 제한 없음).
DEFAULT_CATEGORY_CHOICES = [
    "급여·상여", "4대보험", "원천세·국세", "세금·공과", "임차료·관리비",
    "통신비", "광고비", "카드대금", "보험료", "물류·운송비",
    "수수료", "외상매입 지급", "기타 경비",
]
_CHOICE_COL = 12               # L(숨김): 분류 드롭다운 후보 목록


# 지난 확인 이후 새로 생긴 항목의 강조색 (주황)
NEW_ITEM_FILL = PatternFill("solid", start_color="FFE699")


def _norm_sig(values) -> tuple:
    """비교용 정규화: 날짜는 ISO 문자열, 금액은 반올림 정수로 통일."""
    out = []
    for v in values:
        if isinstance(v, datetime):
            v = v.date()
        if isinstance(v, date):
            out.append(v.isoformat())
        elif isinstance(v, (int, float)):
            out.append(str(int(round(v))))
        else:
            out.append(str(v or "").strip())
    return tuple(out)


def _issue_sig(issue: dict) -> tuple:
    return _norm_sig(issue.get(k) for k in
                     ("구분", "팀명", "은행", "요청ID", "일자", "내용",
                      "금액", "원본파일"))


def review_snapshot(path: Path) -> dict | None:
    """지난 확인 파일에서 '무엇을 보여줬는지'를 읽는다 (새 항목 감지용).

    반환: {"issues": {서명…} 또는 None(시트 없음), "recurring": {이름…},
    "draft": {(일자, 이름)…}} — 시트가 없던 항목은 None으로 두어
    비교(강조)를 건너뛴다.
    """
    from common import DRAFT_REVIEW_SHEET
    try:
        wb = load_workbook(path, data_only=True, read_only=True)
    except Exception:
        return None
    try:
        snap: dict = {"issues": None, "recurring": None, "draft": None}
        if REVIEW_SHEET in wb.sheetnames:
            rows = []
            seen_head = False
            for row in wb[REVIEW_SHEET].iter_rows(max_col=8,
                                                  values_only=True):
                if not seen_head:
                    seen_head = str(row[0] or "").strip() == "구분"
                    continue
                if any(v is not None for v in row):
                    rows.append(_norm_sig(row))
            snap["issues"] = set(rows)
        if "정기지출분석" in wb.sheetnames:
            names = set()
            seen_head = False
            for row in wb["정기지출분석"].iter_rows(max_col=2,
                                                values_only=True):
                val = row[1] if len(row) > 1 else None
                if not seen_head:
                    seen_head = str(val or "").strip() == "정기지출명"
                    continue
                name = str(val or "").strip()
                if name:
                    names.add(name)
            snap["recurring"] = names
        if DRAFT_REVIEW_SHEET in wb.sheetnames:
            keys = set()
            seen_head = False
            for row in wb[DRAFT_REVIEW_SHEET].iter_rows(max_col=2,
                                                        values_only=True):
                if not seen_head:
                    seen_head = str(row[0] or "").strip() == "일자"
                    continue
                if row[0] is not None or (len(row) > 1 and row[1]):
                    keys.add(_norm_sig(row[:2]))
            snap["draft"] = keys
        return snap
    except Exception:
        return None
    finally:
        wb.close()


def diff_new_items(issues: list[dict], recurring: list[dict] | None,
                   draft_table: dict | None,
                   snap: dict | None) -> dict:
    """지난 확인 파일에 없던 새 항목을 찾는다.

    지난 파일에 해당 시트가 없었으면(형식 전환 등) 그 종류는 비교하지
    않는다. 반환: {"issues": {서명}, "recurring": {이름},
    "draft": {(일자, 이름)}, "count": 합계}
    """
    marks = {"issues": set(), "recurring": set(), "draft": set()}
    if snap:
        if snap.get("issues") is not None:
            marks["issues"] = {_issue_sig(i) for i in issues} \
                - snap["issues"]
        if snap.get("recurring") is not None and recurring:
            marks["recurring"] = {str(r.get("정기지출명") or "").strip()
                                  for r in recurring} - snap["recurring"]
        if snap.get("draft") is not None and draft_table:
            marks["draft"] = {_norm_sig(r[:2])
                              for r in draft_table.get("rows", [])} \
                - snap["draft"]
    marks["count"] = (len(marks["issues"]) + len(marks["recurring"])
                      + len(marks["draft"]))
    return marks


def _build_review_guide_sheet(ws, week_key: str, signature: str,
                              has_draft: bool, has_recurring: bool,
                              new_marks: dict | None = None,
                              has_missing: bool = False) -> None:
    """확인 파일 첫 시트 '안내': 사용법 설명 + '확인 완료' 컨트롤."""
    from common import REVIEW_GUIDE_SHEET
    from openpyxl.worksheet.datavalidation import DataValidation

    ws.title = REVIEW_GUIDE_SHEET
    for col, w in (("A", 6), ("B", 20), ("C", 84)):
        ws.column_dimensions[col].width = w

    title = ws.cell(row=1, column=1, value="주간 자금계획 — 확인 단계 안내")
    title.font = Font(name=_FONT, bold=True, size=14, color="1F4E79")

    label = ws["A2"]
    label.value = "확인 완료"
    label.font = Font(name=_FONT, bold=True, size=11)
    confirm = ws[_REVIEW_CONFIRM_CELL]
    confirm.value = "아니오"
    confirm.fill = PatternFill("solid", start_color="FFF2CC")
    confirm.font = Font(name=_FONT, bold=True, size=11)
    confirm.alignment = Alignment(horizontal="center")
    confirm.border = _BORDER
    dv = DataValidation(type="list", formula1='"아니오,예"',
                        allow_blank=True)
    dv.error = "'예' 또는 '아니오'만 입력할 수 있습니다."
    dv.showErrorMessage = True
    ws.add_data_validation(dv)
    dv.add(_REVIEW_CONFIRM_CELL)
    note = ws["C2"]
    note.value = (f"(주차 {week_key})  모든 시트를 검토한 뒤 왼쪽 B2를 "
                  "'예'로 바꾸고 저장하세요 — 통합 결과 파일(경영보고·"
                  "대표보고·라이브 시트)이 곧바로 만들어집니다.")
    note.font = Font(name=_FONT, size=10, color="B36B00")
    ws[_REVIEW_WEEK_CELL] = week_key
    ws[_REVIEW_SIG_CELL] = signature
    for col in ("J", "K"):
        ws.column_dimensions[col].hidden = True

    # 지난 확인 이후 새로 생긴 항목 알림 (3행)
    if new_marks is not None:
        note3 = ws.cell(row=3, column=1)
        n = new_marks.get("count", 0)
        if n:
            parts = []
            if new_marks.get("issues"):
                parts.append(f"확인필요 {len(new_marks['issues'])}건")
            if new_marks.get("recurring"):
                parts.append(f"정기지출분석 {len(new_marks['recurring'])}건")
            if new_marks.get("draft"):
                parts.append(f"자동추정 {len(new_marks['draft'])}건")
            note3.value = (f"⚠ 지난 확인 이후 새로 생긴 항목이 {n}건 "
                           f"있습니다 ({' · '.join(parts)}) — 각 시트에 "
                           "주황색 행으로 표시했으니 꼭 확인해 주세요!")
            note3.font = Font(name=_FONT, bold=True, size=11,
                              color="C00000")
        else:
            note3.value = ("지난 확인 이후 새로 생긴 항목은 없습니다 — "
                           "이전에 확인하신 상태 그대로입니다.")
            note3.font = Font(name=_FONT, size=10, color="1E7145")

    steps = []
    if has_draft:
        steps.append(("자동추정_지출목록",
                      "자동 추정 후보의 반영/제외·일자·금액을 확인합니다. "
                      "'반영'인 행만 자금계획에 들어갑니다. 전체를 한 번에 "
                      "바꾸려면 시트 위 '일괄 설정'(B2)을 고르세요. 고친 "
                      "내용은 원본 목록 파일에도 자동 반영됩니다."))
    steps.append(("확인필요",
                  "사람 확인이 필요한 항목입니다. '예정지출 미출금'은 "
                  "확인용(조치 불필요). '당일 지출·실제 차이'는 유지/보류를 "
                  "고르세요. '계획 없는 실제출금'은 처리 열에 분류를 "
                  "적으면(예: 급여·상여) 기억해서 다음부터 같은 이름의 "
                  "거래는 계정이 자동으로 채워진 채(연두) 올라옵니다."))
    if has_missing:
        steps.append(("정기지출누락",
                      "매월 나가던 정기지출인데 이번 팀 지출예정 파일에 "
                      "없는 항목입니다. 정기지출은 자동으로 계획에 넣지 "
                      "않으니(2026-09-23부터), 실제로 나갈 지출이면 '처리' "
                      "열에서 '계획에 반영'을 고르고, 원칙적으로는 해당 "
                      "팀에 재제출을 요청하세요."))
    if has_recurring:
        steps.append(("정기지출분석",
                      "정기지출의 분류·성격(정기/비정기/제외)을 확인·수정"
                      "합니다. N열에는 분류별 현재 성격이 그대로 보이므로 "
                      "지난번 적용 상태가 유지됩니다 — 바꿀 분류만 고르면 "
                      "표의 성격이 즉시 바뀌어 보입니다. 시트 오른쪽 "
                      "'적용할 성격 안내' 상자를 참고하세요."))
    steps.append(("안내 (이 시트)",
                  "검토가 끝나면 위 '확인 완료'(B2)를 '예'로 바꾸고 "
                  "저장하세요. 실행창이 떠 있으면 저장하는 순간 결과가 "
                  "만들어집니다. 실행창을 이미 닫았다면 '지금 실행'을 한 번 "
                  "더 누르세요 — 기다림 없이 바로 결과가 나옵니다 (상주 "
                  "프로그램이 켜져 있으면 10분 안에 자동)."))

    head_row = 4
    for c, head in enumerate(("순서", "시트", "하는 일"), start=1):
        cell = ws.cell(row=head_row, column=c, value=head)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = _BORDER
    for i, (sheet, desc) in enumerate(steps, start=1):
        r = head_row + i
        num = ws.cell(row=r, column=1, value=f"{i}")
        num.font = Font(name=_FONT, bold=True, size=11, color="1F4E79")
        num.alignment = Alignment(horizontal="center", vertical="center")
        num.border = _BORDER
        name = ws.cell(row=r, column=2, value=sheet)
        name.font = Font(name=_FONT, bold=True, size=10)
        name.alignment = Alignment(vertical="center")
        name.border = _BORDER
        body = ws.cell(row=r, column=3, value=desc)
        body.font = Font(name=_FONT, size=10)
        body.alignment = Alignment(horizontal="left", vertical="center",
                                   wrap_text=True)
        body.border = _BORDER
        ws.row_dimensions[r].height = 44
    tip_row = head_row + len(steps) + 2
    tip = ws.cell(row=tip_row, column=1,
                  value="※ 고친 내용은 전부 이번 결과에 바로 반영됩니다. "
                        "날짜가 주말(토·일)·공휴일이면 붉은 글자로 "
                        "표시됩니다. 확인 후 팀·은행 입력파일을 새로 "
                        "바꾸면 다시 검토 단계부터 시작합니다.")
    tip.font = Font(name=_FONT, size=9, color="808080")


def _build_draft_review_sheet(ws, draft_table: dict,
                              holidays: dict | None = None,
                              new_keys: set | None = None) -> None:
    """'자동추정_지출목록' 시트: 반영/제외 검토 (원본 목록 파일에 역반영)."""
    from common import DRAFT_REVIEW_HEAD_ROW, DRAFT_REVIEW_MODE_CELL
    from openpyxl.worksheet.datavalidation import DataValidation

    ws.merge_cells("A1:F1")
    guide = ws["A1"]
    guide.value = ("자동 추정 후보 목록입니다. '반영'인 행만 자금계획에 "
                   "들어갑니다. 반영/제외·일자·금액을 고치고 저장하세요 — "
                   "확인 완료 후 원본 목록 파일에도 자동 반영됩니다. 전체를 "
                   "한 번에 바꾸려면 '일괄 설정'(B2)을 고르세요.")
    guide.font = Font(name=_FONT, bold=True, size=10, color="B36B00")
    guide.alignment = Alignment(horizontal="left", vertical="center",
                                wrap_text=True)
    ws.row_dimensions[1].height = 30
    label = ws["A2"]
    label.value = "일괄 설정"
    label.font = Font(name=_FONT, bold=True, size=10)
    mode = ws[DRAFT_REVIEW_MODE_CELL]
    mode.value = draft_table.get("mode") or "개별 관리"
    mode.fill = PatternFill("solid", start_color="FFF2CC")
    mode.font = Font(name=_FONT, bold=True, size=10)
    mode.alignment = Alignment(horizontal="center")
    mode.border = _BORDER
    mode_dv = DataValidation(
        type="list", formula1='"개별 관리,전체 반영,전체 제외"',
        allow_blank=True)
    mode_dv.error = "개별 관리, 전체 반영, 전체 제외 중에서만 " \
                    "고를 수 있습니다."
    mode_dv.showErrorMessage = True
    ws.add_data_validation(mode_dv)
    mode_dv.add(DRAFT_REVIEW_MODE_CELL)

    headers = ("일자", "정기지출명", "예상금액", "신뢰도", "반영", "메모")
    for c, (head, w) in enumerate(zip(headers, (12, 24, 14, 9, 9, 24)),
                                  start=1):
        cell = ws.cell(row=DRAFT_REVIEW_HEAD_ROW, column=c, value=head)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = _BORDER
        ws.column_dimensions[get_column_letter(c)].width = w
    flag_dv = DataValidation(type="list", formula1='"반영,제외"',
                             allow_blank=True)
    flag_dv.error = "'반영' 또는 '제외'만 입력할 수 있습니다."
    flag_dv.showErrorMessage = True
    ws.add_data_validation(flag_dv)
    excluded_fill = PatternFill("solid", start_color="EFEFEF")
    r = DRAFT_REVIEW_HEAD_ROW
    for d, name, amount, conf, flag, memo in draft_table.get("rows", []):
        r += 1
        is_new = bool(new_keys) and _norm_sig((d, name)) in new_keys
        values = (d, name, round(amount or 0), conf, flag, memo)
        for c, v in enumerate(values, start=1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.border = _BORDER
            cell.font = _BODY_FONT
            if c == 1 and isinstance(v, date):
                cell.number_format = _DATE
                if is_offday(v, holidays):
                    cell.font = RED_DATE_FONT
            elif c == 3:
                cell.number_format = _MONEY
            if is_new:
                cell.fill = NEW_ITEM_FILL       # 새 항목 강조 (주황)
            elif flag == "제외":
                cell.fill = excluded_fill
        flag_dv.add(ws.cell(row=r, column=5).coordinate)
    last = max(r, DRAFT_REVIEW_HEAD_ROW + 1)
    ws.auto_filter.ref = f"A{DRAFT_REVIEW_HEAD_ROW}:F{last}"
    ws.freeze_panes = f"A{DRAFT_REVIEW_HEAD_ROW + 1}"


def create_issue_workbook(issues: list[dict], out_path: Path,
                          week_key: str = "", signature: str = "",
                          recurring: list[dict] | None = None,
                          draft_table: dict | None = None,
                          holidays: dict | None = None,
                          new_marks: dict | None = None,
                          category_choices: list[str] | None = None,
                          remembered: dict | None = None) -> Path:
    """확인 파일 하나에 검토 시트를 확인 순서대로 담는다.

    category_choices: '계획 없는 실제출금' 처리 드롭다운에 기본 후보와
    함께 보여줄 분류 목록(classify_rules의 기존 분류, 2026-10-04).
    remembered: action_memory 기억 — 반복 항목의 처리 칸에 지난 선택을
    미리 채우고 연두색으로 표시한다(2026-11-23 사용자 요청: 자동으로
    넣어주고 확인만 받기).

    시트: ① 안내(사용법 + '확인 완료' 컨트롤) ② 확인필요(처리 지시)
    ③ 정기지출누락(팀 지출예정 파일에 없는 정기지출 — '계획에 반영'
    선택 항목만 계획에 들어감, 2026-09-23 분리) ④ 정기지출분석
    (recurring 제공 시 — 분류·성격). draft_table을 주면 예전 형식의
    자동추정_지출목록 시트도 만든다(현재 미사용). week_key/signature가
    없으면 확인필요 표 하나만 만든다(기록용).
    """
    from common import DRAFT_REVIEW_SHEET

    wb = Workbook()
    control = bool(week_key or signature)
    # 정기지출 누락 의심은 전용 시트로 분리한다 (2026-09-23 사용자
    # 요청: 정기지출은 결과파일에 넣지 않고 누락 확인만 따로 받는다)
    missing_issues: list[dict] = []
    if control:
        missing_issues = [i for i in issues
                          if i.get("구분") == ISSUE_RECURRING_MISSING]
        issues = [i for i in issues
                  if i.get("구분") != ISSUE_RECURRING_MISSING]
    if control:
        _build_review_guide_sheet(wb.active, week_key, signature,
                                  draft_table is not None,
                                  bool(recurring), new_marks=new_marks,
                                  has_missing=True)
        if draft_table is not None:
            _build_draft_review_sheet(
                wb.create_sheet(DRAFT_REVIEW_SHEET), draft_table, holidays,
                new_keys=(new_marks or {}).get("draft"))
        ws = wb.create_sheet(REVIEW_SHEET)
    else:
        ws = wb.active
        ws.title = REVIEW_SHEET
    start = 1
    if control:
        start = 4
        ws.merge_cells("A1:H1")
        guide = ws["A1"]
        guide.value = ("사람 확인이 필요한 항목입니다. "
                       "'당일 지출·실제 차이'는 오늘 지출계획과 실제 출금이 "
                       "다른 항목입니다: 오늘 나갈 예정이면 '지출 예정(유지)', "
                       "안 나갈 것이면 '보류(제외)'를 고르세요 — 보류는 오늘 "
                       "자금계획에서 빠집니다. '계획 없는 실제출금'은 처리 "
                       "열에서 분류를 고르면(예: 급여·상여) 기억해서 다음부터 "
                       "같은 이름의 거래는 계정을 자동으로 채워 둡니다 — "
                       "새 것이나 애매한 것만 직접 입력하시면 됩니다. "
                       "노란 처리 칸은 누르면 쓰는 법 안내가 뜨고 ▼ 단추로 "
                       "고를 수 있습니다(목록에 없으면 직접 입력, 모르면 "
                       "비워 두기). "
                       "연두색 처리 칸은 지난번에 고르신 값을 자동으로 채운 "
                       "것입니다 — 맞으면 그대로 두고, 아니면 ▼로 바꾸세요. "
                       "정기지출 누락 의심은 '정기지출누락' 시트에서 따로 "
                       "확인하세요. 검토가 끝나면 '안내' 시트의 "
                       "'확인 완료'(B2)를 '예'로 바꾸고 저장하세요.")
        guide.font = Font(name="맑은 고딕", bold=True, size=10,
                          color="B36B00")
        guide.alignment = Alignment(horizontal="left", vertical="center",
                                    wrap_text=True)
        ws.row_dimensions[1].height = 34
    _write_table(ws, _ISSUE_COLUMNS, issues, start_row=start,
                 holidays=holidays)
    if control:
        # '처리' 열(I) + 숨김 데이터 열(J: 지시 항목)
        head = ws.cell(row=start, column=_ACTION_COL, value="처리")
        head.fill = _HEADER_FILL
        head.font = _HEADER_FONT
        head.alignment = Alignment(horizontal="center", vertical="center")
        head.border = _BORDER
        ws.column_dimensions[get_column_letter(_ACTION_COL)].width = 14
        from openpyxl.comments import Comment
        from openpyxl.worksheet.datavalidation import DataValidation
        head.comment = Comment(
            "처리 칸 쓰는 법 (셀을 누르면 개별 안내가 뜹니다)\n"
            "· 계획 없는 실제출금: ▼에서 분류 선택(직접 입력도 가능)\n"
            "  → 저장하면 기억해서 다음부터 자동으로 채워 둡니다(연두)\n"
            "· 당일 지출·실제 차이: 유지 / 보류 선택\n"
            "· 모르면 비워 두세요 — 다음 실행 때 다시 올라옵니다",
            "자금계획 자동화", height=110, width=260)
        action_dv = DataValidation(
            type="list", formula1=f'"{ACTION_INCLUDE},{ACTION_SKIP}"',
            allow_blank=True)
        action_dv.error = f"'{ACTION_INCLUDE}' 또는 '{ACTION_SKIP}'만 " \
                          "입력할 수 있습니다."
        action_dv.showErrorMessage = True
        action_dv.promptTitle = "계획 반영 선택"
        action_dv.prompt = (f"▼에서 고르세요. '{ACTION_INCLUDE}'을 고른 "
                            "항목만 이번 자금계획에 들어갑니다. 기본은 "
                            f"'{ACTION_SKIP}'입니다.")
        action_dv.showInputMessage = True
        ws.add_data_validation(action_dv)
        hold_dv = DataValidation(
            type="list", formula1=f'"{ACTION_KEEP},{ACTION_HOLD}"',
            allow_blank=True)
        hold_dv.error = f"'{ACTION_KEEP}' 또는 '{ACTION_HOLD}'만 " \
                        "입력할 수 있습니다."
        hold_dv.showErrorMessage = True
        hold_dv.promptTitle = "오늘 지출 유지/보류"
        hold_dv.prompt = (f"▼에서 고르세요. 오늘 나갈 지출이면 "
                          f"'{ACTION_KEEP}', 오늘 안 나가면 "
                          f"'{ACTION_HOLD}' — 보류는 오늘 자금계획에서만 "
                          "빠집니다.")
        hold_dv.showInputMessage = True
        ws.add_data_validation(hold_dv)
        # '계획 없는 실제출금' 분류 드롭다운: 기본 후보 + classify_rules의
        # 기존 분류를 숨김 열(L)에 쓰고 목록으로 참조한다. 목록에 없는
        # 분류도 직접 입력할 수 있게 입력 제한은 걸지 않는다 (2026-10-04)
        choices = list(DEFAULT_CATEGORY_CHOICES)
        for c in sorted(set(category_choices or [])):
            if c and c not in choices:
                choices.append(c)
        col_l = get_column_letter(_CHOICE_COL)
        for i, c in enumerate(choices, start=2):
            ws.cell(row=i, column=_CHOICE_COL, value=c)
        ws.column_dimensions[col_l].hidden = True
        unplanned_dv = DataValidation(
            type="list",
            formula1=f"${col_l}$2:${col_l}${1 + len(choices)}",
            allow_blank=True)
        unplanned_dv.showErrorMessage = False    # 직접 입력 허용
        unplanned_dv.promptTitle = "분류 선택 또는 입력"
        unplanned_dv.prompt = ("▼에서 분류를 고르거나 직접 입력하세요. "
                               "저장하면 기억해서 다음부터 같은 이름의 "
                               "거래는 계정이 자동으로 채워진 채(연두) "
                               "올라옵니다. 모르면 비워 두세요 — 다음 "
                               "실행 때 다시 확인합니다.")
        unplanned_dv.showInputMessage = True
        ws.add_data_validation(unplanned_dv)

        # 반복 항목은 지난 선택을 미리 채워 연두색으로 표시한다
        # (2026-11-23 사용자 요청 — action_memory 기억)
        import action_memory as _am

        def _prefill(cell, issue, default, allowed):
            val = _am.lookup(remembered or {}, issue.get("구분"),
                             issue.get("내용"))
            if val and val in allowed and val != default:
                cell.value = val
                cell.fill = PatternFill("solid",
                                        start_color=_am.PREFILL_FILL)

        for r, issue in enumerate(issues, start=start + 1):
            if issue.get("구분") == ISSUE_UNPLANNED:
                # 처리 열에서 분류를 고르면(예: 급여·상여) 기억해 다음부터
                # 같은 이름의 거래에 자동으로 채워 둔다 (2026-09-22 기억,
                # 2026-12-14부터는 숨기지 않고 연두로 보여주고 확인만)
                auto = str(issue.get("자동분류") or "")
                cell = ws.cell(row=r, column=_ACTION_COL, value=auto)
                cell.fill = PatternFill(
                    "solid",
                    start_color=_am.PREFILL_FILL if auto else "FFF2CC")
                cell.font = _BODY_FONT
                cell.alignment = Alignment(horizontal="center")
                cell.border = _BORDER
                unplanned_dv.add(cell.coordinate)
                continue
            if issue.get("당일지시"):
                # 당일 지출·실제 차이: 기본은 '지출 예정(유지)' —
                # '보류(제외)'로 바꾼 항목만 오늘 계획에서 뺀다
                cell = ws.cell(row=r, column=_ACTION_COL, value=ACTION_KEEP)
                cell.fill = PatternFill("solid", start_color="FFF2CC")
                cell.font = _BODY_FONT
                cell.alignment = Alignment(horizontal="center")
                cell.border = _BORDER
                hold_dv.add(cell.coordinate)
                _prefill(cell, issue, ACTION_KEEP,
                         {ACTION_KEEP, ACTION_HOLD})
                continue
            if not issue.get("지시항목"):
                continue
            cell = ws.cell(row=r, column=_ACTION_COL, value=ACTION_SKIP)
            cell.fill = PatternFill("solid", start_color="FFF2CC")
            cell.font = _BODY_FONT
            cell.alignment = Alignment(horizontal="center")
            cell.border = _BORDER
            action_dv.add(cell.coordinate)
            _prefill(cell, issue, ACTION_SKIP,
                     {ACTION_INCLUDE, ACTION_SKIP})
            ws.cell(row=r, column=_ITEM_COL, value=issue.get("지시항목"))
        ws.column_dimensions["J"].hidden = True
        # 지난 확인 이후 새로 생긴 확인필요 항목은 주황색으로 강조
        new_issue_sigs = (new_marks or {}).get("issues") or set()
        if new_issue_sigs:
            for r, issue in enumerate(issues, start=start + 1):
                if _issue_sig(issue) in new_issue_sigs:
                    for c in range(1, 9):
                        ws.cell(row=r, column=c).fill = NEW_ITEM_FILL
        _build_recurring_missing_sheet(
            wb.create_sheet(RECURRING_MISSING_SHEET), missing_issues,
            holidays=holidays, remembered=remembered)
        if recurring:
            _fill_recurring_review_sheet(
                wb.create_sheet("정기지출분석"), recurring,
                new_names=(new_marks or {}).get("recurring"))
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    save_workbook(wb, out_path)
    wb.close()
    return out_path


def _build_recurring_missing_sheet(ws, issues: list[dict],
                                   holidays: dict | None = None,
                                   remembered: dict | None = None) -> None:
    """'정기지출누락' 시트: 팀 지출예정 파일에 없는 정기지출 확인.

    2026-09-23 사용자 확정: 정기지출 추정은 자금계획·결과파일에 넣지
    않는다. 매월 나가던 지출이 이번 팀 지출예정 파일에 없으면 여기
    올라오고, '처리' 열에서 '계획에 반영'을 고른 항목만 이번 계획에
    들어간다(기본 '반영 안 함' — 원칙은 팀 재제출 요청).
    """
    from openpyxl.worksheet.datavalidation import DataValidation

    ws.merge_cells("A1:H1")
    guide = ws["A1"]
    guide.value = ("매월 나가던 정기지출인데 이번 팀 지출예정 파일에서 "
                   "찾지 못한 항목입니다. 정기지출은 자동으로 계획에 넣지 "
                   "않으니, 실제로 나갈 지출이면 '처리' 열에서 '계획에 "
                   "반영'을 고르세요 — 일자(E)·금액(G) 칸을 고치면 고친 "
                   "값으로 들어갑니다. 원칙은 해당 팀에 지출예정 파일 "
                   "재제출을 요청하는 것입니다. 검토가 끝나면 '안내' 시트 "
                   "B2를 '예'로 저장하세요.")
    guide.font = Font(name=_FONT, bold=True, size=10, color="B36B00")
    guide.alignment = Alignment(horizontal="left", vertical="center",
                                wrap_text=True)
    ws.row_dimensions[1].height = 34
    start = 4
    _write_table(ws, _ISSUE_COLUMNS, issues, start_row=start,
                 holidays=holidays)
    head = ws.cell(row=start, column=_ACTION_COL, value="처리")
    head.fill = _HEADER_FILL
    head.font = _HEADER_FONT
    head.alignment = Alignment(horizontal="center", vertical="center")
    head.border = _BORDER
    ws.column_dimensions[get_column_letter(_ACTION_COL)].width = 14
    if not issues:
        note = ws.cell(row=start + 1, column=1,
                       value="이번 구간(실행일~차주 금요일)에 누락 의심 "
                             "정기지출이 없습니다.")
        note.font = Font(name=_FONT, size=10, color="1E7145")
        ws.column_dimensions["J"].hidden = True
        return
    action_dv = DataValidation(
        type="list", formula1=f'"{ACTION_INCLUDE},{ACTION_SKIP}"',
        allow_blank=True)
    action_dv.error = f"'{ACTION_INCLUDE}' 또는 '{ACTION_SKIP}'만 " \
                      "입력할 수 있습니다."
    action_dv.showErrorMessage = True
    action_dv.promptTitle = "계획 반영 선택"
    action_dv.prompt = (f"▼에서 고르세요. '{ACTION_INCLUDE}'을 고른 "
                        "항목만 이번 자금계획에 들어갑니다. 기본은 "
                        f"'{ACTION_SKIP}' — 원칙은 팀 재제출 요청입니다.")
    action_dv.showInputMessage = True
    ws.add_data_validation(action_dv)
    import action_memory as _am
    for r, issue in enumerate(issues, start=start + 1):
        cell = ws.cell(row=r, column=_ACTION_COL, value=ACTION_SKIP)
        cell.fill = PatternFill("solid", start_color="FFF2CC")
        cell.font = _BODY_FONT
        cell.alignment = Alignment(horizontal="center")
        cell.border = _BORDER
        action_dv.add(cell.coordinate)
        # 지난번 '계획에 반영' 선택은 미리 채워 연두색으로 (2026-11-23)
        val = _am.lookup(remembered or {}, issue.get("구분"),
                         issue.get("내용"))
        if val == ACTION_INCLUDE:
            cell.value = val
            cell.fill = PatternFill("solid",
                                    start_color=_am.PREFILL_FILL)
        ws.cell(row=r, column=_ITEM_COL,
                value=issue.get("지시항목") or issue.get("내용"))
    ws.column_dimensions["J"].hidden = True


RECURRING_REVIEW_PREFIX = "정기지출분석"


def recurring_review_name(review_name: str) -> str:
    """확인필요 파일명에서 짝이 되는 정기지출분석 파일명을 만든다."""
    return review_name.replace("확인필요", RECURRING_REVIEW_PREFIX, 1)


def _link_nature_formulas(ws, n_rows: int, n_cats: int) -> None:
    """표의 성격(K열)을 일괄 컨트롤(K4·N열)과 수식으로 연결한다.

    분류별 일괄(N)이나 전체 일괄(K4)을 고르면 표의 성격 칸이 엑셀에서
    즉시 바뀌어 보인다. 칸에 값을 직접 입력하면 그 행은 수식 대신
    입력값이 남는다. 프로그램의 최종 반영 우선순위(전체 > 분류별 >
    개별)는 수확 단계에서 동일하게 적용되므로 표시와 결과가 일치한다.
    """
    last_cat = 5 + max(n_cats, 1)
    cat_m = f"$M$6:$M${last_cat}"
    cat_n = f"$N$6:$N${last_cat}"
    cat_o = f"$O$6:$O${last_cat}"
    for r in range(6, 6 + n_rows):
        cell = ws.cell(row=r, column=11)
        base = cell.value or "정기"
        pick = f"INDEX({cat_n},MATCH($C{r},{cat_m},0))"
        origin = f"INDEX({cat_o},MATCH($C{r},{cat_m},0))"
        cell.value = (
            f'=IF($K$4="전체 정기","정기",'
            f'IF($K$4="전체 비정기","비정기",'
            f'IFERROR(IF({pick}={origin},"{base}",{pick}),'
            f'"{base}")))')


def _fill_recurring_review_sheet(ws, recurring: list[dict],
                                 new_names: set | None = None) -> None:
    """'정기지출분석' 시트: 분류·성격(정기/비정기/제외) 검토·수정.

    성격 적용 우선순위: K4 전체 일괄 > 분류별 일괄(N열) > 개별 행(K열).
    new_names에 든 새 정기지출은 행 전체를 주황색으로 강조한다.
    """
    ws.merge_cells("A1:I1")
    guide = ws["A1"]
    guide.value = ("정기지출의 분류·성격을 검토하세요. N열에는 각 분류의 "
                   "현재 성격이 그대로 보입니다('혼합'=행마다 다름) — "
                   "지난번에 적용한 상태가 유지되므로 바꿀 분류만 고르면 "
                   "됩니다. 적용 우선순위: K4 전체 일괄 > N열 분류별 > "
                   "K열 개별 행. 고친 뒤 저장하고, '안내' 시트의 '확인 "
                   "완료'(B2)를 '예'로 저장하면 이번 결과에 바로 반영됩니다.")
    guide.font = Font(name=_FONT, bold=True, size=10, color="B36B00")
    guide.alignment = Alignment(horizontal="left", vertical="center",
                                wrap_text=True)
    ws.row_dimensions[1].height = 34
    _title(ws, "월 정기지출 분석 — 확인 단계",
           "정기·비정기 = 누락 체크 대상 (계획에는 팀 지출예정 파일 "
           "금액만 반영) / 제외 = 누락 체크도 안 함")
    _write_table(ws, _RECURRING_COLUMNS, _recurring_display(recurring))
    categories = _recurring_categories(recurring)
    add_recurring_controls(ws, 5 + len(recurring), categories=categories)
    _link_nature_formulas(ws, len(recurring), len(categories))
    if new_names:
        for r, it in enumerate(recurring, start=6):
            if str(it.get("정기지출명") or "").strip() in new_names:
                for c in range(1, 12):
                    ws.cell(row=r, column=c).fill = NEW_ITEM_FILL
    # '적용할 성격' 선택지 안내 (P열 안내 상자)
    guide_rows = [
        ("적용할 성격 안내", True),
        ("N열에는 그 분류의 현재 성격이 보입니다 — 그대로 두면 아무것도 "
         "바뀌지 않고, 값을 바꾼 분류만 전체 적용됩니다. '혼합'은 행마다 "
         "성격이 다르다는 표시입니다.", False),
        ("정기 — 매월 도래를 추적해 '정기지출누락' 시트에서 팀 제출 "
         "여부를 대조합니다 (2026-09-23부터 금액을 계획에 자동 반영하지 "
         "않음 — 계획에는 팀 지출예정 파일 금액만)", False),
        ("비정기 — 정기와 같이 누락 대조만 하고, 팀 지출예정 파일에 "
         "적힌 금액만 자금계획에 반영합니다", False),
        ("제외 — 누락 대조도 하지 않습니다 (관리 대상에서 완전 제외)",
         False),
        ("우선순위 — K4 전체 일괄 > N열 분류별 일괄 > K열 개별 행 "
         "(넓은 쪽이 이깁니다)", False),
    ]
    ws.column_dimensions["P"].width = 62
    for i, (text, head) in enumerate(guide_rows, start=5):
        cell = ws.cell(row=i, column=16, value=text)
        if head:
            cell.fill = _HEADER_FILL
            cell.font = _HEADER_FONT
            cell.alignment = Alignment(horizontal="center",
                                       vertical="center")
        else:
            cell.font = Font(name=_FONT, size=9, color="404040")
            cell.fill = PatternFill("solid", start_color="F5F5F5")
            cell.alignment = Alignment(horizontal="left", vertical="center",
                                       wrap_text=True)
        cell.border = _BORDER


def load_review_directives(path: Path) -> list[dict]:
    """확인 완료된 확인필요 파일에서 '계획에 반영' 지시를 읽는다.

    반환 행: {일자, 금액, 항목} — 정기지출 누락 의심 항목 중 사용자가
    '처리' 열(I)을 '계획에 반영'으로 고른 것. 일자(E)·금액(G)을 표에서
    고쳐 두면 고친 값으로 반영된다. '정기지출누락' 시트(2026-09-23
    분리)를 먼저 읽고, 예전 형식(확인필요 시트에 함께 표시)도 계속
    읽는다.
    """
    from common import parse_amount, parse_date
    result: list[dict] = []
    try:
        wb = load_workbook(path, data_only=True, read_only=True)
    except Exception:
        return result
    try:
        for sheet in (RECURRING_MISSING_SHEET, REVIEW_SHEET):
            if sheet not in wb.sheetnames:
                continue
            ws = wb[sheet]
            for row in ws.iter_rows(min_row=5, max_col=_ITEM_COL,
                                    values_only=True):
                action = str(row[_ACTION_COL - 1] or "").strip() \
                    if len(row) >= _ACTION_COL else ""
                if action != ACTION_INCLUDE:
                    continue
                d = parse_date(row[4] if len(row) > 4 else None)   # E: 일자
                amount = parse_amount(row[6] if len(row) > 6 else None) \
                    or 0.0
                name = str(row[_ITEM_COL - 1] or "").strip() \
                    if len(row) >= _ITEM_COL else ""
                if d is None or amount <= 0 or not name:
                    continue
                result.append({"일자": d, "금액": amount, "항목": name})
        return result
    except Exception:
        return result
    finally:
        wb.close()


def load_unplanned_classifications(path: Path) -> list[dict]:
    """확인 완료된 확인필요 파일에서 '계획 없는 실제출금' 분류 지정을 읽는다.

    처리 열(I)에 적은 자유 분류(예: '급여·상여')를 [{이름, 분류}]로
    돌려준다 — 이름은 내용(F)의 거래 표기. 프로그램이 규칙으로 기억해
    다음부터 같은 이름의 거래를 그 분류로 자동 처리한다 (2026-09-22
    사용자 요청). 드롭다운 지시어와 겹치는 값은 무시한다.
    """
    result: list[dict] = []
    known = {ACTION_INCLUDE, ACTION_SKIP, ACTION_KEEP, ACTION_HOLD}
    try:
        wb = load_workbook(path, data_only=True, read_only=True)
    except Exception:
        return result
    try:
        if REVIEW_SHEET not in wb.sheetnames:
            return result
        ws = wb[REVIEW_SHEET]
        for row in ws.iter_rows(min_row=5, max_col=_ACTION_COL,
                                values_only=True):
            if str(row[0] or "").strip() != ISSUE_UNPLANNED:
                continue
            action = str(row[_ACTION_COL - 1] or "").strip() \
                if len(row) >= _ACTION_COL else ""
            name = str(row[5] or "").strip()            # F: 내용(거래 표기)
            if not action or action in known or not name:
                continue
            result.append({"이름": name[:40], "분류": action[:30]})
        return result
    except Exception:
        return result


def load_action_entries(path: Path) -> list[tuple]:
    """확인필요·정기지출누락 시트의 처리 선택을 (구분, 내용, 처리)로 읽는다.

    action_memory 기억용 (2026-11-23 사용자 요청: 반복 항목은 지난
    선택을 미리 채워 확인만 받기). '계획 없는 실제출금'은 분류 기억
    (classify_rules 사용자분류)이 따로 담당하므로 뺀다. 기본값 선택도
    돌려준다 — 사용자가 기본값으로 되돌린 것을 기억이 덮지 않도록.
    """
    result: list[tuple] = []
    try:
        wb = load_workbook(path, data_only=True, read_only=True)
    except Exception:
        return result
    try:
        for sheet in (REVIEW_SHEET, RECURRING_MISSING_SHEET):
            if sheet not in wb.sheetnames:
                continue
            ws = wb[sheet]
            for row in ws.iter_rows(min_row=5, max_col=_ACTION_COL,
                                    values_only=True):
                kind = str(row[0] or "").strip()
                if not kind or kind == ISSUE_UNPLANNED:
                    continue
                action = str(row[_ACTION_COL - 1] or "").strip() \
                    if len(row) >= _ACTION_COL else ""
                name = str(row[5] or "").strip()        # F: 내용
                if action and name:
                    result.append((kind, name, action))
        return result
    except Exception:
        return result
    finally:
        wb.close()


def load_intraday_holds(path: Path) -> set:
    """확인 완료된 확인필요 파일에서 '보류(제외)' 지시를 읽는다.

    '당일 지출·실제 차이' 행의 처리 열(I)을 '보류(제외)'로 고른 항목의
    요청ID(D열) 집합 — 그 항목의 남은 예정 금액은 오늘 자금계획에서
    뺀다. 기본값 '지출 예정(유지)'는 계획대로 반영한다.
    """
    holds: set = set()
    try:
        wb = load_workbook(path, data_only=True, read_only=True)
    except Exception:
        return holds
    try:
        if REVIEW_SHEET not in wb.sheetnames:
            return holds
        ws = wb[REVIEW_SHEET]
        for row in ws.iter_rows(min_row=5, max_col=_ACTION_COL,
                                values_only=True):
            kind = str(row[0] or "").strip()
            if kind != ISSUE_INTRADAY:
                continue
            action = str(row[_ACTION_COL - 1] or "").strip() \
                if len(row) >= _ACTION_COL else ""
            req_id = str(row[3] or "").strip()          # D: 요청ID
            if action == ACTION_HOLD and req_id:
                holds.add(req_id)
        return holds
    except Exception:
        return holds
    finally:
        wb.close()


def review_confirmed(path: Path) -> tuple[bool, str, str]:
    """확인 파일의 (확인 완료 여부, 주차, 입력 서명)을 읽는다.

    컨트롤은 '안내' 시트 B2에 있다. 예전 형식(확인필요 시트에 컨트롤)
    파일도 계속 읽을 수 있게 두 시트를 차례로 본다.
    """
    from common import REVIEW_GUIDE_SHEET
    try:
        wb = load_workbook(path, data_only=True, read_only=True)
    except Exception:
        return False, "", ""
    try:
        for name in (REVIEW_GUIDE_SHEET, REVIEW_SHEET):
            if name not in wb.sheetnames:
                continue
            ws = wb[name]
            week = str(ws[_REVIEW_WEEK_CELL].value or "").strip()
            sig = str(ws[_REVIEW_SIG_CELL].value or "").strip()
            if not week and not sig:
                continue
            ok = str(ws[_REVIEW_CONFIRM_CELL].value
                     or "").strip().startswith("예")
            return ok, week, sig
        return False, "", ""
    except Exception:
        return False, "", ""
    finally:
        wb.close()


def find_confirmed_review(review_dir: Path, week_key: str,
                          signature: str = "") -> Path | None:
    """이번 주차·현재 입력자료에 대해 '확인 완료'된 확인필요 파일을 찾는다.

    확인 후 입력파일이 바뀌면 서명이 달라져 다시 확인 단계로 돌아간다.
    """
    review_dir = Path(review_dir)
    if not review_dir.exists():
        return None
    for p in sorted(review_dir.glob("확인필요_*.xlsx"),
                    key=lambda x: x.stat().st_mtime, reverse=True):
        ok, week, sig = review_confirmed(p)
        if ok and week == week_key and (not signature or sig == signature):
            return p
    return None


def verify_workbook(path: Path, expected_sheets: list[str] | None = None) -> bool:
    """저장된 결과파일을 다시 열어 검증한다 (31번 항목)."""
    expected = expected_sheets or EXPECTED_SHEETS
    try:
        wb = load_workbook(path, read_only=True)
    except Exception:
        return False
    try:
        names = set(wb.sheetnames)
        return all(sheet in names for sheet in expected)
    finally:
        wb.close()
