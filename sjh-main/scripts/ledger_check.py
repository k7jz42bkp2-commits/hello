"""수치 대장(ledger/ledger.csv)의 형식과, 출처에 적은 위치에 값이 글자 그대로 있는지 확인한다.

판단은 하지 않는다. 항목마다 (파일, 위치, 찾을 글자)를 정해 두고 그 줄에서 찾기만 한다.
- md 파일 위치: 파일 줄 번호(1부터). G-M3-03 메모 포함
- 근거표 위치: 근거표 # 번호 행
- csv 위치: 머리행을 뺀 데이터 행 번호(rules/aggregation_rules.md 1절)
실행: python scripts/ledger_check.py
"""
import csv
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "ledger" / "ledger.csv"
MIN = ROOT / "outputs/m1/minutes.md"
EVI = ROOT / "outputs/m1/evidence.md"
SUM = ROOT / "outputs/m2/summary.csv"
TR1 = ROOT / "inputs/m1/G-M1-01_공고개정회의_전사본.md"
MEMO = ROOT / "inputs/m3/G-M3-03_정정메모_정정공고.md"
# M4(week2)
MIN4 = ROOT / "outputs/m4/minutes.md"
EVI4 = ROOT / "outputs/m4/evidence.md"
SUM4 = ROOT / "outputs/m4/summary.csv"
TR4 = ROOT / "inputs/m4/G-M4-01_후속회의_전사본.md"
MEMO4 = ROOT / "inputs/m4/G-M4-03_정정메모.md"
EVIDENCE = (EVI, EVI4)
COLS = ["항목ID", "항목", "값", "단위", "기준일", "출처", "비고"]

# 항목ID: [(파일, 위치, 찾을 글자), ...]
CHECKS = {
    "G-L01": [(TR1, 7, "제2026-41호")],
    "G-L02": [(TR1, 55, "10. 26.(월) 게시가 맞습니다"), (MIN, 17, "2026. 10. 26.(월) 게시"), (EVI, 4, "2026. 10. 26.(월)")],
    "G-L03": [(TR1, 31, "2026. 11. 2.(월)~"), (MEMO, 13, "접수 시작일 2026. 11. 2.(월)은 그대로"),
              (MIN, 44, "2026. 11. 2.(월)~"), (EVI, 8, "2026. 11. 2.(월)~")],
    "G-L04": [(MEMO, 12, "→ 2026. 11. 20.(금)"), (MEMO, 11, "2차 정정공고(v3)가 게시됨"),
              (MEMO, 6, "2026. 11. 4.(수)"), (MIN, 44, "~11. 20.(금)"),
              (EVI, 8, "~11. 13.(금)")],  # EVI #8: 비고의 변경 전 값 근거
    "G-L05": [(SUM, 3, "민원,유효 민원 수,48,건"), (SUM, 2, "민원,제외 행 수(중복),2,행"), (MIN, 24, "48건")],
    "G-L06": [(SUM, 4, "민원유형,자격·소득,23,건"), (MIN, 25, "자격·소득 문의가 가장 많고"), (EVI, 6, "자격·소득")],
    "G-L07": [(SUM, 15, "처리상태,미처리(접수·처리중),16,건")],
    "G-L08": [(SUM, 22, "예산,예산 합계,127600000,원")],
    "G-L09": [(SUM, 23, "예산,집행 합계,99430000,원")],
    "G-L10": [(SUM, 25, "예산,집행률,77.9,%"), (SUM, 27, "예산,정정 반영 참고 집행률,77.7,%")],
    "G-L11": [(TR1, 59, "제출 기한은 11. 6.(금)"), (MIN, 47, "2026. 11. 6.(금)"), (EVI, 15, "2026. 11. 6.(금)")],
    "G-L12": [(TR1, 49, "11. 4.(목) 14:00"), (MIN, 31, "11. 4.(목)"), (MIN, 57, "11. 4.(목)"), (EVI, 12, "11. 4.(목)")],
    # M4(week2)
    "G-L13": [(SUM4, 4, "민원,유효 민원 수,41,건"), (MIN4, 24, "유효 민원 41건"), (EVI4, 5, "유효 41건")],
    "G-L14": [(SUM4, 5, "민원유형,자격·소득,18,건"), (MIN4, 24, "자격·소득 18건"), (EVI4, 5, "자격·소득 18건")],
    "G-L15": [(SUM4, 16, "처리상태,미처리(접수·처리중),14,건"), (MIN4, 24, "미처리(접수·처리중) 14건"),
              (EVI4, 5, "미처리 14건")],
    "G-L16": [(TR4, 35, "11. 4.(수) 게시입니다"), (MIN4, 17, "2026. 11. 4.(수) 게시"), (EVI4, 6, "2026. 11. 4.(수)")],
    "G-L17": [(MEMO4, 12, "→ 2026. 11. 13.(금)"), (MIN4, 46, "2026. 11. 13.(금)"),
              (TR4, 33, "11. 11.(수)에 게시"), (EVI4, 12, "2026. 11. 11.(수)")],  # TR4 [10]·EVI4 #12: 비고의 변경 전 값 근거
    "G-L18": [(TR4, 29, "11. 12.(목)까지 회신"), (TR4, 39, "상담 인력 예산은 11. 12.(목) 회신"),
              (MIN4, 47, "2026. 11. 12.(목)"), (EVI4, 11, "2026. 11. 12.(목)")],
}


def line_at(path, pos):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if path in EVIDENCE:
        for ln in lines:
            if ln.startswith(f"| {pos} |"):
                return ln
        return ""
    idx = pos if path.suffix == ".csv" else pos - 1  # csv: 데이터 행 번호(머리행 제외)
    return lines[idx] if 0 <= idx < len(lines) else ""


def main():
    errors = []
    with LEDGER.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLS:
            errors.append(f"열 불일치: {reader.fieldnames}")
        rows = list(reader)
    for i, r in enumerate(rows, 1):
        rid = r["항목ID"]
        if rid != f"G-L{i:02d}":
            errors.append(f"{rid}: 항목ID 순번 오류(G-L{i:02d} 기대)")
        for col in ("값", "기준일"):
            v = r[col]
            if (col == "기준일" or r["단위"] == "날짜") and not v.startswith("{확인 필요"):
                try:
                    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
                        raise ValueError
                    date.fromisoformat(v)
                except ValueError:
                    errors.append(f"{rid}: {col} '{v}' 날짜 형식 오류")
        for path, pos, needle in CHECKS.get(rid, []):
            where = f"{path.relative_to(ROOT)} {'#' if path in EVIDENCE else ''}{pos}"
            ok = needle in line_at(path, pos)
            print(f"{'일치' if ok else '없음'}  {rid}  {where}  '{needle}'")
            if not ok:
                errors.append(f"{rid}: {where}에 '{needle}' 없음")
        if rid not in CHECKS:
            errors.append(f"{rid}: 대조 위치 미정")
    # 설명회 요일 확인(확인 필요 근거)
    print(f"참고  2026-11-04 요일: {'월화수목금토일'[date(2026, 11, 4).weekday()]}")
    print(f"\n항목 {len(rows)}개, 오류 {len(errors)}건")
    for e in errors:
        print("  -", e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
