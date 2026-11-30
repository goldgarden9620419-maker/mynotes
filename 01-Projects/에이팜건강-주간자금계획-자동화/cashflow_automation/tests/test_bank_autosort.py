# -*- coding: utf-8 -*-
"""은행 파일 평면 구조 테스트 (2026-11-30 사용자 요청: 하위 폴더 폐지).

은행 폴더(02_은행거래내역) 바로 아래 파일을 파일별로 은행 판별
(파일명 → 상단 문구 → 계좌 이력)해 읽는다. 옛 하위 폴더가 남아
있으면 그 안의 파일도 함께 읽고, migrate_folder_layout이 번호
재정렬·하위 폴더 평탄화를 담당한다.
"""
from openpyxl import Workbook

import backup_manager
import bank_loader


class _Cfg:
    def __init__(self, root, state):
        self._root, self.state_dir = root, state
        self.base_dir = root.parent

    def folder(self, key):
        base = {"bank_root": self._root}
        if key in base:
            return base[key]
        return self.base_dir / {
            "confidential_admin": "01_지출계획",
            "base_workbook": "03_기준파일",
            "output": "04_결과",
            "review": "05_확인필요",
            "log": "06_실행로그",
            "backup": "07_백업",
            "archive": "99_지난자료",
        }[key]

    def bank_dir(self, bank):
        return self._root / bank


def _cfg(tmp_path):
    root = tmp_path / "02_은행거래내역"
    root.mkdir()
    return _Cfg(root, tmp_path)


def _xlsx(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    wb.save(path)
    wb.close()


_BANK_ROWS = [["거래일자", "출금액", "입금액", "잔액", "내용"],
              ["2026-11-24", 1000, 0, 5000, "점심"]]


def test_한폴더_파일을_파일별로_판별해_읽는다(tmp_path):
    cfg = _cfg(tmp_path)
    _xlsx(cfg._root / "국민4577_1130.xlsx", _BANK_ROWS)
    _xlsx(cfg._root / "농협_1130.xlsx", _BANK_ROWS)
    _xlsx(cfg._root / "거래내역조회.xlsx",
          [["우리은행 거래내역조회"]] + _BANK_ROWS)
    data = bank_loader.load_all_banks(cfg)
    assert sorted(data["detected"]) == [
        ("거래내역조회.xlsx", "우리은행"),
        ("국민4577_1130.xlsx", "국민은행"),
        ("농협_1130.xlsx", "농협")]
    assert data["missing_banks"] == []
    banks = {r["은행"] for r in data["rows"]}
    assert banks == {"국민은행", "농협", "우리은행"}


def test_판별불가_파일은_경고하고_누락은_막지_않는다(tmp_path):
    cfg = _cfg(tmp_path)
    _xlsx(cfg._root / "국민_1130.xlsx", _BANK_ROWS)
    _xlsx(cfg._root / "모르는파일.xlsx", [["무언가"], ["내용 없음"]])
    data = bank_loader.load_all_banks(cfg)
    kinds = [i["구분"] for i in data["issues"]]
    assert "은행 구분 불가" in kinds
    # 판별 못 한 파일이 있으니 누락 안내에 유보 문구가 붙는다
    miss = [i for i in data["issues"] if i["구분"] == "은행 자료 누락"]
    assert all("판별 못 한 파일" in i["내용"] for i in miss)


def test_옛_하위폴더_파일도_함께_읽는다(tmp_path):
    cfg = _cfg(tmp_path)
    _xlsx(cfg._root / "농협" / "농협_1120.xls".replace(".xls", ".xlsx"),
          _BANK_ROWS)
    data = bank_loader.load_all_banks(cfg)
    assert "농협" not in data["missing_banks"]
    assert any(r["은행"] == "농협" for r in data["rows"])


def test_마이그레이션_번호재정렬과_하위폴더_평탄화(tmp_path):
    base = tmp_path / "자금계획_자동화"
    old_bank = base / "03_은행거래내역"
    _xlsx(old_bank / "국민은행" / "국민_1120.xlsx", _BANK_ROWS)
    _xlsx(old_bank / "오늘파일.xlsx", _BANK_ROWS)
    (base / "05_결과").mkdir(parents=True)
    (base / "05_결과" / "주간자금계획_x.xlsx").write_bytes(b"x")

    class _MCfg:
        base_dir = base
        state_dir = base / "00_프로그램"

        def folder(self, key):
            return base / {"confidential_admin": "01_지출계획",
                           "bank_root": "02_은행거래내역",
                           "base_workbook": "03_기준파일",
                           "output": "04_결과",
                           "review": "05_확인필요",
                           "log": "06_실행로그",
                           "backup": "07_백업",
                           "archive": "99_지난자료"}[key]

    notes = backup_manager.migrate_folder_layout(_MCfg())
    assert not old_bank.exists()
    assert not (base / "05_결과").exists()
    new_bank = base / "02_은행거래내역"
    assert (new_bank / "오늘파일.xlsx").exists()
    assert (new_bank / "국민_1120.xlsx").exists()      # 하위 폴더 평탄화
    assert not (new_bank / "국민은행").exists()
    assert (base / "04_결과" / "주간자금계획_x.xlsx").exists()
    assert notes                                        # 수행 내역 보고
    # 두 번째 호출은 할 일이 없다
    assert backup_manager.migrate_folder_layout(_MCfg()) == []
