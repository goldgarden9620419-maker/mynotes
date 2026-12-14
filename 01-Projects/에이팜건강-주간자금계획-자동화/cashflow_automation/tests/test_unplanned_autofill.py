# -*- coding: utf-8 -*-
"""계획없는출금 계정 자동 입력 테스트 (2026-12-14 사용자 요청).

사용자가 전에 계정을 입력해 기억된 출금은 더 이상 숨기지 않고,
확인필요 시트에 계정이 자동 입력된 채(연두)로 올라온다. 새 것·애매한
것만 빈칸(노랑)으로 남아 사용자가 직접 입력한다. 내장 규칙으로만
분류된 출금(카드대금 등)은 전처럼 확인 대상에서 빠진다.
"""
from datetime import date

from openpyxl import load_workbook

import bank_classifier
import excel_report
import payment_matcher
from action_memory import PREFILL_FILL
from common import BANK_REFLECT_OK


def _tx(name, cls="", user=False):
    tx = {"거래일": date(2026, 12, 14), "은행": "우리은행",
          "계좌": "220351", "적요": "", "기재내용·상대방": name,
          "출금액": 100000.0, "입금액": 0.0, "내부이체": False,
          "자동분류": cls, "반영상태": BANK_REFLECT_OK,
          "원본파일": "우리_1214.xlsx"}
    if user:
        tx["_사용자분류"] = True
    return tx


def test_classify_rows가_사용자분류_적중을_표시한다():
    rules = {"rules": [], "사용자분류": [
        {"이름": "SKB6486358411 통신요금", "분류": "통신비"}]}
    hit = _tx("SKB6486358411 통신요금")
    miss = _tx("처음보는거래처")
    bank_classifier.classify_rows([hit, miss], rules)
    assert hit["자동분류"] == "통신비" and hit.get("_사용자분류") is True
    assert not miss.get("_사용자분류")


def test_기억된_출금은_unplanned_known으로_분리():
    base = date(2026, 12, 14)
    new = _tx("처음보는거래처")                       # 미분류 → 직접 입력
    remembered = _tx("SKB 통신요금", "통신비", user=True)  # 기억 → 자동 입력
    builtin = _tx("국민카드 결제", "카드대금")         # 내장 규칙 → 숨김 유지
    res = payment_matcher.match_payments([], [new, remembered, builtin], base)
    assert [e["거래처"].strip() for e in res["unplanned"]] == ["처음보는거래처"]
    known = res["unplanned_known"]
    assert len(known) == 1
    assert known[0]["거래처"].strip() == "SKB 통신요금"
    assert known[0]["자동분류"] == "통신비"


def test_확인시트_자동입력은_연두_빈칸은_노랑(tmp_path):
    issues = [
        {"구분": excel_report.ISSUE_UNPLANNED, "은행": "우리은행",
         "내용": "처음보는거래처", "금액": 100000},
        {"구분": excel_report.ISSUE_UNPLANNED, "은행": "우리은행",
         "내용": "SKB 통신요금", "금액": 100000, "자동분류": "통신비"},
    ]
    out = excel_report.create_issue_workbook(
        issues, tmp_path / "확인필요_test.xlsx",
        week_key="2026-W51", signature="sig")
    ws = load_workbook(out)["확인필요"]
    blank, auto = ws.cell(row=5, column=9), ws.cell(row=6, column=9)
    assert not blank.value
    assert str(blank.fill.start_color.rgb).endswith("FFF2CC")
    assert auto.value == "통신비"
    assert str(auto.fill.start_color.rgb).endswith(PREFILL_FILL)


def test_자동입력된_계정도_저장하면_다시_수확된다(tmp_path):
    """자동 입력 값을 사용자가 고치면 고친 값이 기억을 덮어쓴다."""
    issues = [{"구분": excel_report.ISSUE_UNPLANNED, "은행": "우리은행",
               "내용": "SKB 통신요금", "금액": 100000, "자동분류": "통신비"}]
    out = excel_report.create_issue_workbook(
        issues, tmp_path / "확인필요_test.xlsx",
        week_key="2026-W51", signature="sig")
    wb = load_workbook(out)
    wb["확인필요"].cell(row=5, column=9, value="지급수수료")  # 사용자가 수정
    wb.save(out)
    got = excel_report.load_unplanned_classifications(out)
    assert got == [{"이름": "SKB 통신요금", "분류": "지급수수료"}]
