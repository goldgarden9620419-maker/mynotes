# -*- coding: utf-8 -*-
"""입력 폴더 자동 정리 테스트 (2026-11-30 사용자 요청).

지우지 않고 99_지난자료로 옮긴다: 옛 취합 지출계획(최신 3개 유지),
통일 취합 사용 중의 옛 팀별 파일, 옛 주간대조(최신 2개 유지),
은행 폴더 루트에 오래 방치된 판별 불가 파일. 최근 파일은 안 건드림.
"""
import os
import time
from pathlib import Path

import backup_manager
import team_loader


class _Cfg:
    def __init__(self, base):
        self.base = Path(base)

    def folder(self, key):
        return self.base / {
            "confidential_admin": "02_경영지원_대외비",
            "general_teams": "01_일반팀_지출계획",
            "review": "06_확인필요",
            "bank_root": "03_은행거래내역",
            "archive": "99_지난자료",
        }[key]


def _mk(path, days_old):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    old = time.time() - days_old * 86400
    os.utime(path, (old, old))
    return path


def test_옛_취합과_주간대조와_방치파일을_보관으로(tmp_path, monkeypatch):
    cfg = _Cfg(tmp_path)
    plans = cfg.folder("confidential_admin")
    for i, days in enumerate([70, 60, 50, 40, 10, 5, 1]):
        _mk(plans / f"지출계획_2026-{i:02d}.xlsx", days)
    for i, days in enumerate([80, 75, 40, 10, 2]):
        _mk(cfg.folder("review") / f"주간대조_{i}.xlsx", days)
    _mk(cfg.folder("bank_root") / "정체불명.xlsx", 40)
    _mk(cfg.folder("bank_root") / "오늘받은파일.xlsx", 0)
    _mk(cfg.folder("general_teams") / "CS팀_주간지출계획.xlsx", 50)
    monkeypatch.setattr(team_loader, "find_consolidated_file",
                        lambda folder: plans / "지출계획_2026-06.xlsx")

    moved = backup_manager.tidy_input_folders(cfg)

    # 02: 최신 3개(10·5·1일 전) 유지, 나머지 4개 보관
    assert len(list(plans.glob("*.xlsx"))) == 3
    assert len(list((cfg.folder("archive") / "지난입력파일" /
                     "취합지출계획").glob("*.xlsx"))) == 4
    # 01: 통일 취합 사용 중 → 옛 팀별 파일 보관 + 빈 폴더 자체 제거
    assert not cfg.folder("general_teams").exists()
    # 06: 최신 2개 유지, 3개 보관
    assert len(list(cfg.folder("review").glob("주간대조_*.xlsx"))) == 2
    # 03 루트: 오래 방치된 것만 보관, 오늘 파일은 유지
    assert not (cfg.folder("bank_root") / "정체불명.xlsx").exists()
    assert (cfg.folder("bank_root") / "오늘받은파일.xlsx").exists()
    assert len(moved) == 4 + 2 + 3 + 1   # 팀별: 파일 1 + 폴더 제거 1


def test_현재_사용_취합본은_오래돼도_보존(tmp_path, monkeypatch):
    cfg = _Cfg(tmp_path)
    plans = cfg.folder("confidential_admin")
    keep = _mk(plans / "지출계획_현재사용.xlsx", 60)
    for i, days in enumerate([5, 4, 3]):
        _mk(plans / f"지출계획_2026-{i:02d}.xlsx", days)
    monkeypatch.setattr(team_loader, "find_consolidated_file",
                        lambda folder: keep)
    backup_manager.tidy_input_folders(cfg)
    assert keep.exists()                       # 사용 중이면 안 옮김


def test_지출계획은_7일만_지나면_정리(tmp_path, monkeypatch):
    """2026-12-14 사용자 요청: 매주 새로 오는 지출계획은 더 빨리 정리."""
    cfg = _Cfg(tmp_path)
    plans = cfg.folder("confidential_admin")
    for i, days in enumerate([10, 6, 3, 2, 1]):
        _mk(plans / f"지출계획_2026-{i:02d}.xlsx", days)
    monkeypatch.setattr(team_loader, "find_consolidated_file",
                        lambda folder: plans / "지출계획_2026-04.xlsx")
    backup_manager.tidy_input_folders(cfg)
    # 최신 3개(1·2·3일) 유지, 10일 전 것은 보관, 6일 전 것은 아직 유지
    assert not (plans / "지출계획_2026-00.xlsx").exists()
    assert (plans / "지출계획_2026-01.xlsx").exists()


def test_취합_미사용이면_팀별_파일은_그대로(tmp_path, monkeypatch):
    cfg = _Cfg(tmp_path)
    cfg.folder("confidential_admin").mkdir(parents=True)
    team = _mk(cfg.folder("general_teams") / "CS팀_주간지출계획.xlsx", 50)
    monkeypatch.setattr(team_loader, "find_consolidated_file",
                        lambda folder: None)
    backup_manager.tidy_input_folders(cfg)
    assert team.exists()
