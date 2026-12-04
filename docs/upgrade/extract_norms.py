"""스킬 파일의 문장 기준선을 만들고 비교한다.

두 가지 목록을 만든다.
- norms: 규범 문장(반드시·금지·필수·않는다·최대·이상 …). 사람이 읽고 규칙 변화를 훑는 용도.
  따옴표 안의 예시 질문과 표 머리글은 마커 검사에서 뺀다.
- all: skills/ 아래 모든 문장(표 셀·코드 줄 포함). Phase 1(구조 이동)처럼 "옮기기만 한" 변경에서
  사라지거나 바뀐 문장이 없는지 확인하는 용도. 파일 위치는 비교하지 않고 내용만 비교한다.

기준선 목록은 저장소에 커밋하지 않는다(스킬 문장이 중복돼 grep 결과를 흐린다).
기준 커밋에서 다시 뽑아 비교한다:
  B=$(mktemp -d); git archive <기준 커밋> skills | tar -x -C "$B"
  python3 -I docs/upgrade/extract_norms.py all --root "$B/skills" > "$B/base.tsv"
  python3 -I docs/upgrade/extract_norms.py all --diff "$B/base.tsv"
all 대신 norms를 쓰면 규범 문장만 본다.
"""
import glob
import re
import sys
from collections import Counter

MARKERS = re.compile(
    r"반드시|금지|필수|절대|않는다|않고|않게|않도록|않음|말고|마라|말라|안 된다|하지 않|닫지 않|넘어가지 않"
    r"|만 한다|건너뛰지|해야|있어야|수 없|최대|이상|이내|항상|예외 없이|우선한다|기본값|하나만|한 번 이상"
)
QUOTED = re.compile(r'"[^"\n]*"|“[^”\n]*”')
SPLIT = re.compile(r"(?<=[.!?。])\s+|\s+—\s+|\s*\|\s*")
HEADER_ROW = re.compile(r"^\s*\|.*\|\s*$")
SEPARATOR_ROW = re.compile(r"^\s*\|[\s|:-]+\|\s*$")


def normalize(s: str) -> str:
    s = re.sub(r"[*_`>#]", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip(" -·:|")


def iter_parts(root: str):
    for path in sorted(glob.glob(f"{root}/**/*.md", recursive=True)):
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
        for i, line in enumerate(lines):
            if SEPARATOR_ROW.match(line):
                continue
            is_header = (
                HEADER_ROW.match(line)
                and i + 1 < len(lines)
                and SEPARATOR_ROW.match(lines[i + 1])
            )
            for part in SPLIT.split(line):
                n = normalize(part)
                if len(n) >= 4:
                    yield path, n, bool(is_header)


def extract(kind: str, root: str) -> list[tuple[str, str]]:
    rows = []
    for path, n, is_header in iter_parts(root):
        path = "skills/" + path[len(root):].lstrip("/")
        if kind == "all":
            rows.append((path, n))
        elif not is_header and len(n) >= 8 and MARKERS.search(QUOTED.sub("", n)):
            rows.append((path, n))
    return rows


def main() -> None:
    args = sys.argv[1:]
    if not args or args[0] not in ("norms", "all"):
        sys.exit(__doc__)
    root = "skills"
    if "--root" in args:
        i = args.index("--root")
        root = args[i + 1].rstrip("/")
        del args[i : i + 2]
    rows = extract(args[0], root)
    if len(args) == 3 and args[1] == "--diff":
        with open(args[2], encoding="utf-8") as f:
            base = Counter(line.rstrip("\n").split("\t", 1)[1] for line in f if "\t" in line)
        now = Counter(n for _, n in rows)
        missing, added = base - now, now - base
        print(f"# 기준선 {sum(base.values())}개 · 현재 {sum(now.values())}개")
        print(f"# 사라진 문장 {sum(missing.values())}개")
        for s, c in sorted(missing.items()):
            print(f"-\t{c}\t{s}")
        print(f"# 새로 생긴 문장 {sum(added.values())}개")
        for s, c in sorted(added.items()):
            print(f"+\t{c}\t{s}")
        return
    for path, n in rows:
        print(f"{path}\t{n}")


if __name__ == "__main__":
    main()
