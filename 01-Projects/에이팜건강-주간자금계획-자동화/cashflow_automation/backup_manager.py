# -*- coding: utf-8 -*-
"""백업·격리·임시폴더·지난자료 관리 (31번 항목)."""
from __future__ import annotations

import shutil
import tempfile
import zipfile
from datetime import datetime, timedelta
from pathlib import Path


def backup_inputs(cfg, week_key: str,
                  input_files: list[Path]) -> Path | None:
    """실행 전 입력파일을 zip으로 백업한다."""
    backup_dir = cfg.folder("backup")
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_path = backup_dir / f"입력백업_{week_key}_{stamp}.zip"
    try:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
            for path in input_files:
                path = Path(path)
                if path.exists():
                    z.write(path, arcname=f"{path.parent.name}/{path.name}")
        return zip_path
    except OSError:
        return None


def quarantine_file(cfg, path: Path, reason: str) -> Path | None:
    """손상파일을 05_확인필요/손상파일로 옮겨 격리한다."""
    path = Path(path)
    if not path.exists():
        return None
    target_dir = cfg.folder("review") / "손상파일"
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = target_dir / f"{stamp}_{path.name}"
    try:
        shutil.move(str(path), str(target))
        (target_dir / f"{stamp}_{path.stem}_사유.txt").write_text(
            reason, encoding="utf-8")
        return target
    except OSError:
        return None


class TempWorkspace:
    """작업 중 임시폴더. 정상 완료 시에만 결과폴더로 옮긴다."""

    def __init__(self, cfg):
        self.output_dir = cfg.folder("output")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir = Path(tempfile.mkdtemp(prefix="._작업중_",
                                              dir=str(self.output_dir)))
        self.moved: list[Path] = []

    def path(self, filename: str) -> Path:
        return self.temp_dir / filename

    def commit(self, filenames: list[str], unique_fn) -> list[Path]:
        """임시폴더의 결과물을 결과폴더로 이동한다(덮어쓰기 금지)."""
        moved = []
        for name in filenames:
            src = self.temp_dir / name
            if not src.exists():
                continue
            dst = unique_fn(self.output_dir / name)
            shutil.move(str(src), str(dst))
            moved.append(dst)
        self.moved = moved
        self.cleanup()
        return moved

    def cleanup(self) -> None:
        """실패 시에도 호출: 임시파일 정리."""
        try:
            shutil.rmtree(self.temp_dir, ignore_errors=True)
        except OSError:
            pass


_OUTPUT_PREFIXES = ("주간자금계획", "확인필요", "정기지출분석")


def _sweep_to_archive(src_dir, archive_dir, keep_names) -> int:
    """keep_names에 없는 결과 파일을 archive_dir로 옮긴다."""
    moved = 0
    if not src_dir.exists():
        return 0
    for path in src_dir.iterdir():
        if not path.is_file() or not path.name.startswith(_OUTPUT_PREFIXES):
            continue
        if path.name in keep_names:
            continue
        archive_dir.mkdir(parents=True, exist_ok=True)
        target = archive_dir / path.name
        if target.exists():
            stamp = datetime.now().strftime("%H%M%S")
            target = archive_dir / f"{path.stem}_{stamp}{path.suffix}"
        try:
            shutil.move(str(path), str(target))
            moved += 1
        except OSError:
            continue
    return moved


def archive_superseded_outputs(cfg, keep_output_names,
                               keep_review_names=()) -> int:
    """04_결과·05_확인필요에는 최신 실행 결과만 남긴다.

    이전 실행 파일은 지우지 않고 99_지난자료/지난결과로 이동한다
    (같은 주에 여러 번 실행해도 결과 폴더가 어지럽지 않도록).
    """
    archive_dir = cfg.folder("archive") / "지난결과"
    moved = _sweep_to_archive(cfg.folder("output"), archive_dir,
                              set(keep_output_names))
    moved += archive_superseded_reviews(cfg, keep_review_names)
    return moved


def _move_unique(path, dest_dir) -> bool:
    """파일을 보관 폴더로 옮긴다 (이름 겹치면 시각을 붙여 보존)."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / path.name
    if target.exists():
        stamp = datetime.now().strftime("%H%M%S")
        target = dest_dir / f"{path.stem}_{stamp}{path.suffix}"
    try:
        shutil.move(str(path), str(target))
        return True
    except OSError:
        return False


# 2026-11-30 폴더 번호 재정렬 (01_일반팀 폐지로 당김): 옛 이름 → 새 키
_FOLDER_RENAMES = [                    # (2026-11-30 이전의 옛 이름, 새 키)
    ("02_경영지원_대외비", "confidential_admin"),   # → 01_지출계획
    ("03_은행거래내역", "bank_root"),               # → 02_은행거래내역
    ("04_기준파일", "base_workbook"),               # → 03_기준파일
    ("05_결과", "output"),                          # → 04_결과
    ("06_확인필요", "review"),                      # → 05_확인필요
    ("07_실행로그", "log"),                         # → 06_실행로그
    ("08_백업", "backup"),                          # → 07_백업
]


def migrate_folder_layout(cfg) -> list[str]:
    """옛 폴더 구조를 새 구조로 이사한다 (2026-11-30 사용자 요청).

    ① 번호 재정렬: 옛 이름 폴더가 있으면 새 이름으로 바꾼다 (새
    폴더가 이미 있으면 내용물을 합치고 옛 폴더 제거).
    ② 은행별 하위 폴더(국민은행·농협·우리은행) 폐지: 파일을 은행
    폴더 바로 아래로 올린다.
    실행 시작 때마다 불려도 할 일이 없으면 아무것도 안 한다.
    """
    notes: list[str] = []
    base = cfg.base_dir
    for old_name, key in _FOLDER_RENAMES:
        old = base / old_name
        new = cfg.folder(key)
        if not old.is_dir() or old == new:
            continue
        if not new.exists():
            try:
                old.rename(new)
                notes.append(f"{old_name} → {new.name}")
                continue
            except OSError:
                continue
        for p in list(old.iterdir()):        # 새 폴더가 이미 있으면 합침
            try:
                if p.is_file():
                    _move_unique(p, new)
                elif not (new / p.name).exists():
                    shutil.move(str(p), str(new / p.name))
                elif (new / p.name).is_dir():
                    # 같은 이름 하위 폴더가 양쪽에 있으면 내용물만 합침
                    for q in list(p.iterdir()):
                        if q.is_file():
                            _move_unique(q, new / p.name)
                    p.rmdir()
            except OSError:
                continue
        try:
            old.rmdir()
            notes.append(f"{old_name} → {new.name} (합침)")
        except OSError:
            pass
    root = cfg.folder("bank_root")
    for sub in ("국민은행", "농협", "우리은행"):
        d = root / sub
        if not d.is_dir():
            continue
        for p in list(d.iterdir()):
            try:
                if p.name == ".gitkeep":
                    p.unlink()
                elif p.is_file():
                    _move_unique(p, root)
            except OSError:
                continue
        try:
            d.rmdir()
            notes.append(f"은행 하위 폴더 폐지: {sub}")
        except OSError:
            pass
    return notes


def tidy_input_folders(cfg, keep_plans: int = 3,
                       keep_reconciles: int = 2,
                       stale_days: int = 21,
                       plan_stale_days: int = 7) -> list[str]:
    """입력·확인 폴더를 정리한다 (2026-11-30 사용자 요청: 폴더 정리).

    지우지 않고 99_지난자료로 옮긴다. 최근 파일(stale_days 이내 수정)은
    건드리지 않는다. 지출계획은 매주 새 파일이 오므로 더 짧은
    plan_stale_days(기본 7일)를 쓴다 (2026-12-14 사용자 요청: 쌓이는
    은행·지출자료 자동 정리).
    - 02 취합: 최신 keep_plans개(+현재 사용 취합본)만 남김
      → 지난입력파일/취합지출계획
    - 01 팀별: 통일 취합 사용 중이면 옛 팀별 파일 → 지난입력파일/팀별지출계획
    - 06 주간대조: 최신 keep_reconciles개만 남김 → 지난결과
    - 03 루트: 은행 판별이 안 돼 오래 방치된 파일 → 지난입력파일/기타
    반환: "파일명 → 보관폴더" 목록 (로그용).
    """
    import time

    import team_loader

    moved: list[str] = []
    archive = cfg.folder("archive")
    cutoff = time.time() - stale_days * 86400
    plan_cutoff = time.time() - plan_stale_days * 86400

    def _old(p, limit=None) -> bool:
        try:
            return p.stat().st_mtime < (limit or cutoff)
        except OSError:
            return False

    # ── 02 취합 지출계획: 최신 keep_plans개 + 현재 사용본만 남김
    plans_dir = cfg.folder("confidential_admin")
    if plans_dir.exists():
        files = sorted((p for p in plans_dir.glob("*.xlsx")
                        if not p.name.startswith("~$")),
                       key=lambda p: (p.stat().st_mtime, p.name),
                       reverse=True)
        keep = {p.name for p in files[:keep_plans]}
        current = team_loader.find_consolidated_file(plans_dir)
        if current is not None:
            keep.add(current.name)
        for p in files[keep_plans:]:
            if p.name in keep or not _old(p, plan_cutoff):
                continue
            if _move_unique(p, archive / "지난입력파일" / "취합지출계획"):
                moved.append(f"{p.name} → 지난입력파일/취합지출계획")

    # ── 01 팀별 파일: 통일 취합 사용 중이면 옛 파일은 보관하고,
    #    다 비면 폴더 자체도 없앤다 (2026-11-30 사용자 요청: 안 쓰는
    #    폴더 정리 — 취합 파일이 없어지면 검증이 다시 팀별 파일을
    #    요구하지만, 취합 체제에서는 읽지 않는 폴더다)
    teams_dir = cfg.folder("general_teams")
    if teams_dir.exists() and \
            team_loader.find_consolidated_file(plans_dir) is not None:
        for p in sorted(teams_dir.glob("*.xlsx")):
            if p.name.startswith("~$") or not _old(p):
                continue
            if _move_unique(p, archive / "지난입력파일" / "팀별지출계획"):
                moved.append(f"{p.name} → 지난입력파일/팀별지출계획")
        try:
            leftovers = [p for p in teams_dir.iterdir()
                         if p.name not in (".gitkeep",)]
            if not leftovers:
                for junk in teams_dir.iterdir():
                    junk.unlink()
                teams_dir.rmdir()
                moved.append(f"{teams_dir.name} 폴더 제거 (사용 안 함)")
        except OSError:
            pass

    # ── 06 주간대조: 최신 keep_reconciles개만 남김
    review_dir = cfg.folder("review")
    if review_dir.exists():
        recs = sorted(review_dir.glob("주간대조_*.xlsx"),
                      key=lambda p: (p.stat().st_mtime, p.name),
                      reverse=True)
        for p in recs[keep_reconciles:]:
            if _move_unique(p, archive / "지난결과"):
                moved.append(f"{p.name} → 지난결과")

    # ── 03 루트: 은행 판별 실패로 오래 방치된 파일 (자동 분류가 매번
    #    실패해 남아 있는 것) — 지출계획 등 엉뚱한 파일 포함
    bank_root = cfg.folder("bank_root")
    if bank_root.exists():
        import bank_loader
        for p in sorted(bank_root.glob("*")):
            if (not p.is_file() or p.name.startswith("~$")
                    or p.suffix.lower() not in bank_loader.SUPPORTED_SUFFIXES
                    or not _old(p)):
                continue
            if _move_unique(p, archive / "지난입력파일" / "기타"):
                moved.append(f"{p.name} → 지난입력파일/기타")
    return moved


def archive_superseded_reviews(cfg, keep_names=()) -> int:
    """05_확인필요 폴더에 지정한 파일만 남기고 지난 것은 보관으로 옮긴다."""
    archive_dir = cfg.folder("archive") / "지난결과"
    return _sweep_to_archive(cfg.folder("review"), archive_dir,
                             set(keep_names))


def archive_superseded_bank_files(cfg, bank_rows: list[dict]) -> int:
    """계좌별 최신 거래일을 담은 은행 파일만 남기고 이전 파일을 옮긴다.

    어떤 파일의 모든 계좌가 다른 파일에서 더 최신 거래일로 대체되면
    그 파일을 99_지난자료/지난입력파일/<은행>/ 으로 이동한다 (삭제 아님).
    과거 거래는 bank_history.csv 이력으로 계속 보존된다.
    """
    file_meta: dict[tuple, dict] = {}
    for r in bank_rows:
        fn = r.get("원본파일")
        bank = r.get("은행")
        acct = r.get("계좌") or ""
        d = r.get("거래일")
        if not fn or fn == "history" or not bank or d is None:
            continue
        accounts = file_meta.setdefault((bank, fn), {})
        if acct not in accounts or d > accounts[acct]:
            accounts[acct] = d

    acct_latest: dict[tuple, object] = {}
    for (bank, _fn), accounts in file_meta.items():
        for acct, d in accounts.items():
            key = (bank, acct)
            if key not in acct_latest or d > acct_latest[key]:
                acct_latest[key] = d

    moved = 0
    for (bank, fn), accounts in file_meta.items():
        if not all(acct_latest[(bank, acct)] > d
                   for acct, d in accounts.items()):
            continue  # 이 파일이 어느 계좌든 최신이면 남긴다
        # 평면 구조(은행 폴더 바로 아래)가 기본, 옛 하위 폴더도 지원
        src = cfg.folder("bank_root") / fn
        if not src.exists():
            src = cfg.bank_dir(bank) / fn
        if not src.exists():
            continue
        target_dir = cfg.folder("archive") / "지난입력파일" / bank
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / fn
        if target.exists():
            stamp = datetime.now().strftime("%H%M%S")
            target = target_dir / f"{src.stem}_{stamp}{src.suffix}"
        try:
            shutil.move(str(src), str(target))
            moved += 1
        except OSError:
            continue
    return moved


def purge_old_archive(cfg, keep_days: int = 14) -> int:
    """99_지난자료에서 보관 기간이 지난 파일을 삭제한다 (빈 폴더 정리 포함).

    지난자료는 잘못 옮겨진 파일을 되찾기 위한 임시 보관소이므로,
    keep_days가 지난 파일은 지워 폴더가 계속 커지지 않게 한다
    (2026-09-20 사용자 요청). keep_days=0이면 정리하지 않는다.
    """
    if keep_days <= 0:
        return 0
    archive_dir = cfg.folder("archive")
    if not archive_dir.exists():
        return 0
    cutoff = datetime.now() - timedelta(days=keep_days)
    removed = 0
    for path in sorted(archive_dir.rglob("*"), reverse=True):
        try:
            if path.is_file():
                if datetime.fromtimestamp(path.stat().st_mtime) < cutoff:
                    path.unlink()
                    removed += 1
            elif path.is_dir() and not any(path.iterdir()):
                path.rmdir()
        except OSError:
            continue
    return removed


def archive_old_outputs(cfg, keep_days: int = 35) -> int:
    """오래된 결과물을 99_지난자료로 이동한다. 기존 결과물은 지우지 않는다."""
    output_dir = cfg.folder("output")
    archive_dir = cfg.folder("archive")
    archive_dir.mkdir(parents=True, exist_ok=True)
    cutoff = datetime.now() - timedelta(days=keep_days)
    moved = 0
    if not output_dir.exists():
        return 0
    for path in output_dir.iterdir():
        if not path.is_file():
            continue
        try:
            if datetime.fromtimestamp(path.stat().st_mtime) < cutoff:
                target = archive_dir / path.name
                if target.exists():
                    stamp = datetime.now().strftime("%H%M%S")
                    target = archive_dir / f"{path.stem}_{stamp}{path.suffix}"
                shutil.move(str(path), str(target))
                moved += 1
        except OSError:
            continue
    return moved
