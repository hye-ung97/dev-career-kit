"""모의면접 회차 데이터를 GoodNotes 복습용 PDF 2개로 만든다 (코넬 노트 + 손글씨체).

    python3 -I goodnotes_pdf.py <회차 데이터.py>                 # HTML만 만든다
    python3 -I goodnotes_pdf.py <회차 데이터.py> --pdf           # HTML + PDF
    python3 -I goodnotes_pdf.py <회차 데이터.py> --pdf --root DIR

- 회차 데이터는 파이썬 모듈 하나다. 형식과 작성 규칙은 references/goodnotes-pdf.md,
  빈 틀은 assets/goodnotes-round-template.py에 있다. 이 파일은 그리기만 한다.
- 결과물은 <root>/<OUT_DIR>/ 아래에 생긴다. root를 주지 않으면 데이터 파일이 있는 폴더의 상위 폴더다
  (예: interview-notes/goodnotes/rounds/round{N}.py → interview-notes/goodnotes/).
    feedback.html, concepts.html, {PDF_PREFIX}_질문별피드백.pdf, {PDF_PREFIX}_개념노트.pdf
- PDF는 Chrome·Chromium·Edge의 headless 인쇄로 만든다. 경로는 CHROME_PATH 환경변수가 있으면 그것을,
  없으면 흔한 설치 위치와 PATH에서 찾는다. 웹폰트(Pretendard, Nanum Pen Script)를 받으므로 네트워크가 필요하다.
- 브라우저가 없으면 HTML만 남기고 종료 코드 3으로 끝난다(HTML을 브라우저에서 열어 PDF로 인쇄하면 된다).
"""
import argparse
import html
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

# 코드 블록 한 줄에 들어가는 폭(영문 고정폭 글자 기준). 한글은 약 1.7자로 센다.
# 실측: 79.3은 한 줄에 들어갔고 86.9는 접혔다.
CODE_WIDTH_LIMIT = 80
WIDE_CHAR_WIDTH = 1.7

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]
CHROME_COMMANDS = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "msedge"]


def fmt(text: str) -> str:
    """HTML 이스케이프 후 `코드`만 <code>로 바꾼다."""
    escaped = html.escape(text, quote=False)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)


def load_round(path: Path):
    """회차 데이터 파일을 모듈로 읽는다(-I 모드에서도 동작하도록 경로로 직접 로드).
    데이터 폴더(스킬 assets, interview-notes)에 __pycache__를 남기지 않는다."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("round_data", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ───────────────────────── 데이터 검사 ─────────────────────────

MODULE_ATTRS = ["DOC_LABEL", "DATE", "PDF_PREFIX", "OUT_DIR", "COVER_SUB", "COVER_FACTS",
                "CONCEPT_SUB", "REVIEW_ORDER", "SECTIONS", "CONCEPTS"]
SECTION_KEYS = ["id", "project", "topic", "meta", "items", "summary"]
ITEM_KEYS = ["qn", "tag", "kw", "q", "ans"]
CONCEPT_KEYS = ["id", "title", "related", "definition", "why", "principles", "answer", "refs"]


def validate(d) -> list:
    """빠진 필드를 모아 돌려준다. 하나라도 있으면 그리지 않는다."""
    errors = [f"모듈 속성 {name}이 없습니다." for name in MODULE_ATTRS if not hasattr(d, name)]
    if errors:
        return errors
    for s, sec in enumerate(d.SECTIONS):
        where = f"SECTIONS[{s}]({sec.get('id', '?')})"
        errors += [f"{where}: '{key}'가 없습니다." for key in SECTION_KEYS if key not in sec]
        for i, item in enumerate(sec.get("items", [])):
            spot = f"{where}.items[{i}]({item.get('qn', '?')})"
            errors += [f"{spot}: '{key}'가 없습니다." for key in ITEM_KEYS if not item.get(key)]
            if not (item.get("model") or item.get("code") or item.get("model_list")):
                errors.append(f"{spot}: model·code·model_list 중 하나는 있어야 합니다.")
            if item.get("kind") not in (None, "say", "tip"):
                errors.append(f"{spot}: kind는 'say' 또는 'tip'이어야 합니다.")
    for c, concept in enumerate(d.CONCEPTS):
        where = f"CONCEPTS[{c}]({concept.get('id', '?')})"
        errors += [f"{where}: '{key}'가 없습니다." for key in CONCEPT_KEYS if not concept.get(key)]
    return errors


def display_width(line: str) -> float:
    return sum(WIDE_CHAR_WIDTH if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in line)


def code_warnings(d) -> list:
    """코드 블록에서 PDF 폭을 넘을 줄을 알려 준다(경고만, 빌드는 계속)."""
    warnings = []
    for sec in d.SECTIONS:
        for item in sec["items"]:
            for line in (item.get("code") or "").splitlines():
                if display_width(line) > CODE_WIDTH_LIMIT:
                    warnings.append(f"{item['qn']}: 코드 줄이 길어 접힙니다(폭 {display_width(line):.0f}) → {line.strip()[:40]}…")
    return warnings


# ───────────────────────── 공통 스타일 ─────────────────────────

def css(doc_label: str, running_title: str) -> str:
    return """
@page {
  size: A4;
  margin: 17mm 15mm 15mm 15mm;
  @top-left { content: "%(doc)s"; font: 400 8pt "Pretendard", sans-serif; color: #4b5670; vertical-align: bottom; padding-bottom: 2.5mm; border-bottom: 0.3mm solid #1f2a44; }
  @top-center { content: ""; vertical-align: bottom; padding-bottom: 2.5mm; border-bottom: 0.3mm solid #1f2a44; }
  @top-right { content: "%(title)s"; font: 400 8pt "Pretendard", sans-serif; color: #4b5670; vertical-align: bottom; padding-bottom: 2.5mm; border-bottom: 0.3mm solid #1f2a44; }
  @bottom-left { content: "%(title)s"; font: 400 7.5pt "Pretendard", sans-serif; color: #7a8299; vertical-align: top; padding-top: 3mm; }
  @bottom-right { content: counter(page) " / " counter(pages); font: 400 7.5pt "Pretendard", sans-serif; color: #7a8299; vertical-align: top; padding-top: 3mm; }
}
@page :first {
  @top-left { content: none; border: none; }
  @top-center { content: none; border: none; }
  @top-right { content: none; border: none; }
  @bottom-left { content: none; }
  @bottom-right { content: none; }
}
:root {
  --ink: #1f2a44; --ink-soft: #4b5670; --rule: #c9cdd6; --tint: #eef1f7; --accent: #2c4a8a; --pen: #2f56a8;
  --hand: "Nanum Pen Script", cursive;
}
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
html, body { margin: 0; background: #fff; }
body { color: var(--ink); font-family: "Pretendard", "Apple SD Gothic Neo", sans-serif; font-size: 9.6pt; line-height: 1.55; word-break: keep-all; overflow-wrap: anywhere; }
p { margin: 0; }
code { font-family: "SF Mono", Menlo, monospace; font-size: 0.86em; background: #f1f3f7; padding: 0 0.25em; border-radius: 2px; word-break: break-all; }
a { color: inherit; text-decoration: none; }
.hl { background: linear-gradient(transparent 62%%, #dfe7f7 62%%); }

/* 표지 */
.cover { break-after: page; padding-top: 22mm; }
.cover .docline { font-size: 9pt; color: var(--ink-soft); border-bottom: 0.3mm solid var(--ink); padding-bottom: 2.5mm; }
.cover h1 { font-family: var(--hand); font-weight: 400; font-size: 54pt; line-height: 1; margin: 16mm 0 3mm; letter-spacing: 0; }
.cover .sub { font-size: 11pt; color: var(--ink-soft); }
.cover .facts { margin-top: 12mm; display: grid; grid-template-columns: 30mm 1fr; row-gap: 2.2mm; border-top: 0.2mm solid var(--rule); padding-top: 5mm; }
.cover .facts dt { font-family: var(--hand); font-size: 15pt; line-height: 1.1; color: var(--pen); }
.cover .facts dd { margin: 0; }
.cover h2 { font-family: var(--hand); font-weight: 400; font-size: 24pt; margin: 12mm 0 2mm; line-height: 1; }
.toc { list-style: none; margin: 0; padding: 0; border-top: 0.2mm solid var(--rule); }
.toc li { display: grid; grid-template-columns: 38mm 1fr auto; gap: 4mm; padding: 2.4mm 0; border-bottom: 0.2mm solid var(--rule); }
.toc .p { color: var(--ink-soft); font-size: 8.6pt; }
.toc .t { font-weight: 600; }
.toc .q { font-family: var(--hand); font-size: 15pt; line-height: 1.1; color: var(--pen); }
.legend { margin-top: 8mm; font-size: 8.6pt; color: var(--ink-soft); background: var(--tint); padding: 3.5mm 4.5mm; border-radius: 1.2mm; }
.legend b { color: var(--ink); }

/* 소주제 */
.topic { break-before: page; }
.topic-head { padding: 1mm 0 3.2mm; border-bottom: 0.2mm solid var(--rule); }
.topic-head .proj { font-size: 9pt; color: var(--ink-soft); margin: 0; font-weight: 400; }
.topic-head h3, .topic-head h2.solo { font-family: var(--hand); font-weight: 400; font-size: 29pt; line-height: 1.05; margin: 0.5mm 0 0.8mm; letter-spacing: 0; }
.topic-head .meta { font-size: 8.8pt; color: var(--ink-soft); }
.row { display: grid; grid-template-columns: 34mm 1fr; border-bottom: 0.2mm solid var(--rule); break-inside: avoid; }
.cue { padding: 2.7mm 3.5mm 2.7mm 0; border-right: 0.2mm solid var(--rule); }
.cue h4 { font-family: var(--hand); font-weight: 400; font-size: 25pt; line-height: 0.95; margin: 0; letter-spacing: 0; }
.cue .tag { display: block; margin-top: 1.4mm; font-size: 7.8pt; color: var(--ink-soft); line-height: 1.4; }
.cue .kw { display: block; margin-top: 2.2mm; font-family: var(--hand); font-size: 14.5pt; line-height: 1.1; color: var(--pen); }
.note { padding: 2.7mm 0 2.7mm 4.5mm; }
.note .q { font-weight: 700; font-size: 10pt; margin-bottom: 1.6mm; }
.note dl { margin: 0; display: grid; grid-template-columns: 16mm 1fr; row-gap: 0.9mm; column-gap: 2.5mm; }
.note dt { font-size: 8pt; font-weight: 600; color: var(--ink-soft); padding-top: 0.4mm; }
.note dd { margin: 0; }
.model { margin-top: 2.4mm; background: var(--tint); padding: 2.4mm 3.4mm 2.6mm; border-radius: 1mm; }
.model .lbl { display: block; font-family: var(--hand); font-size: 14.5pt; line-height: 1; color: var(--pen); margin-bottom: 0.8mm; }
.model ol { margin: 0; padding-left: 5mm; }
.model .extra { margin-top: 1.6mm; font-size: 8.4pt; color: var(--ink-soft); }
pre { margin: 1.6mm 0 1.8mm; padding: 2.4mm 3mm; background: #fff; border: 0.2mm solid var(--rule); border-radius: 1mm; font-family: "SF Mono", Menlo, monospace; font-size: 7.6pt; line-height: 1.5; white-space: pre-wrap; }
.topic-end { break-inside: avoid; margin-top: 3mm; }
.topic-end .verdict { background: var(--tint); border-radius: 1mm; padding: 2.6mm 3.6mm; }
.topic-end .verdict .lbl { font-family: var(--hand); font-size: 15pt; color: var(--pen); line-height: 1; margin-right: 2mm; }

/* 개념 노트 */
.concept { break-before: page; }
.concept .cue .lab { font-family: var(--hand); font-size: 17pt; line-height: 1.05; color: var(--pen); }
.concept ol.principles { margin: 0; padding-left: 5mm; }
.concept ol.principles li { margin-bottom: 1.6mm; }
.concept .def { font-weight: 600; font-size: 10.4pt; }
""" % {"doc": doc_label, "title": running_title}


HEAD = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<title>{title}</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Nanum+Pen+Script&display=block">
<style>{css}</style>
</head>
<body>
"""


def row_html(item: dict) -> str:
    parts = [
        '<div class="row">',
        '<div class="cue">',
        f'<h4>{fmt(item["qn"])}</h4>',
        f'<span class="tag">{fmt(item["tag"])}</span>',
        f'<span class="kw">{fmt(item["kw"])}</span>',
        '</div>',
        '<div class="note">',
        f'<p class="q">{fmt(item["q"])}</p>',
        '<dl>',
        f'<dt>내 답변</dt><dd>{fmt(item["ans"])}</dd>',
    ]
    if item.get("good"):
        parts.append(f'<dt>좋았던 점</dt><dd>{fmt(item["good"])}</dd>')
    if item.get("bad"):
        parts.append(f'<dt>아쉬운 점</dt><dd>{fmt(item["bad"])}</dd>')
    parts.append('</dl>')

    label = item.get("label", "다음엔 이렇게")
    parts.append(f'<div class="model"><span class="lbl">{fmt(label)}</span>')
    if item.get("code"):
        parts.append(f'<pre>{html.escape(item["code"], quote=False)}</pre>')
    if item.get("model_list"):
        parts.append('<ol>' + ''.join(f'<li>{fmt(x)}</li>' for x in item["model_list"]) + '</ol>')
    if item.get("model"):
        text = fmt(item["model"])
        parts.append(f'<p>"{text}"</p>' if item.get("kind") == "say" else f'<p>{text}</p>')
    if item.get("extra"):
        parts.append(f'<p class="extra">{fmt(item["extra"])}</p>')
    parts.append('</div>')
    parts.append('</div></div>')
    return "\n".join(parts)


def q_range(items) -> str:
    start = items[0]["qn"].split("–")[0]
    end = items[-1]["qn"].split("–")[-1].lstrip("Q")
    return start if start.lstrip("Q") == end else f"{start}–{end}"


def build_feedback(d) -> str:
    title = "질문별 상세 피드백"
    out = [HEAD.format(title=f"{title} · {d.DOC_LABEL}", css=css(d.DOC_LABEL, title))]

    # 표지
    out.append('<section class="cover">')
    out.append(f'<p class="docline">{d.DOC_LABEL} · {d.DATE}</p>')
    out.append(f'<h1>{title}</h1>')
    out.append(f'<p class="sub">{fmt(d.COVER_SUB)}</p>')
    out.append('<dl class="facts">')
    for label, value in d.COVER_FACTS:
        out.append(f'<dt>{fmt(label)}</dt><dd>{fmt(value)}</dd>')
    out.append('</dl>')
    out.append('<h2>목차</h2><ol class="toc">')
    for sec in d.SECTIONS:
        name = sec["topic"] or sec["meta"]
        # qrange: 질문 번호가 이어지지 않는 소주제(예: 뒤에서 물은 기여 확인)는 데이터에서 범위를 직접 적는다
        qrange = sec.get("qrange") or q_range(sec["items"])
        out.append(f'<li><span class="p">{fmt(sec["project"])}</span><a class="t" href="#{sec["id"]}">{fmt(name)}</a><span class="q">{fmt(qrange)}</span></li>')
    out.append('</ol>')
    out.append('<p class="legend"><b>읽는 법</b> · 왼쪽 단서 칸은 질문 번호, 깊이(L1 사실·경계 → L2 선택 근거 → L3 내부 동작 → L4 실패 → L5 설계 판단), 꼬리질문 단계, 키워드예요. '
               '오른쪽은 내 답변·좋았던 점·아쉬운 점·다음엔 이렇게. 소주제 끝에는 총평이 있어요. 목차 항목을 누르면 해당 페이지로 이동해요.</p>')
    out.append('</section>')

    current_project = None
    for sec in d.SECTIONS:
        out.append(f'<section class="topic" id="{sec["id"]}">')
        out.append('<div class="topic-head">')
        if sec["topic"]:
            if sec["project"] != current_project:
                out.append(f'<h2 class="proj">{fmt(sec["project"])}</h2>')
            else:
                out.append(f'<p class="proj">{fmt(sec["project"])}</p>')
            out.append(f'<h3>{fmt(sec["topic"])}</h3>')
        else:
            out.append(f'<h2 class="solo">{fmt(sec["project"])}</h2>')
        out.append(f'<p class="meta">{fmt(sec["meta"])}</p>')
        out.append('</div>')
        current_project = sec["project"]
        for item in sec["items"]:
            out.append(row_html(item))
        out.append('<div class="topic-end">')
        out.append(f'<p class="verdict"><span class="lbl">소주제 총평</span>{fmt(sec["summary"])}</p>')
        out.append('</div>')
        out.append('</section>')

    out.append('</body></html>')
    return "\n".join(out)


def build_concepts(d) -> str:
    title = "개념 노트"
    out = [HEAD.format(title=f"{title} · {d.DOC_LABEL}", css=css(d.DOC_LABEL, title))]

    out.append('<section class="cover">')
    out.append(f'<p class="docline">{d.DOC_LABEL} · {d.DATE}</p>')
    out.append(f'<h1>{title}</h1>')
    out.append(f'<p class="sub">{fmt(d.CONCEPT_SUB)}</p>')
    out.append('<h2>목차</h2><ol class="toc">')
    for i, c in enumerate(d.CONCEPTS, 1):
        out.append(f'<li><span class="p">개념 {i}</span><a class="t" href="#{c["id"]}">{fmt(c["title"])}</a><span class="q">{fmt(c["related"].split("|")[0].replace("관련 질문", "").strip())}</span></li>')
    out.append('</ol>')
    out.append('<p class="legend"><b>읽는 법</b> · 왼쪽 단서 칸만 보고 오른쪽 내용을 먼저 말해 본 뒤 확인하세요. '
               f'<b>복습 순서</b> · {fmt(d.REVIEW_ORDER)}</p>')
    out.append('</section>')

    for i, c in enumerate(d.CONCEPTS, 1):
        out.append(f'<section class="concept" id="{c["id"]}">')
        out.append('<div class="topic-head">')
        out.append(f'<p class="proj">개념 노트 {i}</p>')
        out.append(f'<h2 class="solo">{fmt(c["title"])}</h2>')
        out.append(f'<p class="meta">{fmt(c["related"])}</p>')
        out.append('</div>')
        rows = [
            ("한 줄 정의", f'<p class="def"><span class="hl">{fmt(c["definition"])}</span></p>'),
            ("왜 걸렸나", f'<p>{fmt(c["why"])}</p>'),
            ("핵심 원리", '<ol class="principles">' + ''.join(f'<li>{fmt(p)}</li>' for p in c["principles"]) + '</ol>'),
            ("이렇게<br>답했으면", f'<div class="model" style="margin-top:0"><p>"{fmt(c["answer"])}"</p></div>'),
            ("더 볼 것", f'<p>{fmt(c["refs"])}</p>'),
        ]
        for label, body in rows:
            out.append(f'<div class="row"><div class="cue"><span class="lab">{label}</span></div><div class="note">{body}</div></div>')
        out.append('</section>')

    out.append('</body></html>')
    return "\n".join(out)


# ───────────────────────── PDF 인쇄 ─────────────────────────

def find_chrome():
    """CHROME_PATH → 흔한 설치 위치 → PATH 순서로 headless 인쇄가 되는 브라우저를 찾는다."""
    env = os.environ.get("CHROME_PATH")
    if env and Path(env).exists():
        return env
    for candidate in CHROME_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    for command in CHROME_COMMANDS:
        found = shutil.which(command)
        if found:
            return found
    return None


def to_pdf(chrome: str, html_path: Path, pdf_path: Path) -> None:
    """headless로 인쇄한다. 웹폰트(Pretendard, Nanum Pen Script)를 받을 시간을 준다."""
    subprocess.run(
        [
            chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
            "--run-all-compositor-stages-before-draw", "--virtual-time-budget=15000",
            f"--print-to-pdf={pdf_path}", html_path.as_uri(),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="모의면접 회차 데이터를 GoodNotes 복습용 PDF로 만든다.")
    parser.add_argument("data", help="회차 데이터 파일(.py)")
    parser.add_argument("--pdf", action="store_true", help="HTML과 함께 PDF도 만든다")
    parser.add_argument("--root", help="OUT_DIR의 기준 폴더(기본: 데이터 파일 폴더의 상위 폴더)")
    args = parser.parse_args()

    data_path = Path(args.data).resolve()
    data = load_round(data_path)
    errors = validate(data)
    if errors:
        print("데이터 형식 오류:", *errors, sep="\n  - ", file=sys.stderr)
        return 2
    for warning in code_warnings(data):
        print(f"경고: {warning}", file=sys.stderr)

    root = Path(args.root).resolve() if args.root else data_path.parent.parent
    out_dir = (root / data.OUT_DIR).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    feedback = out_dir / "feedback.html"
    concepts = out_dir / "concepts.html"
    feedback.write_text(build_feedback(data), encoding="utf-8")
    concepts.write_text(build_concepts(data), encoding="utf-8")

    if args.pdf:
        chrome = find_chrome()
        if not chrome:
            print(f"PDF를 만들 브라우저(Chrome·Chromium·Edge)를 찾지 못했습니다. HTML만 만들었습니다 → {out_dir}\n"
                  "CHROME_PATH 환경변수로 경로를 알려 주거나, HTML을 브라우저에서 열어 PDF로 인쇄하세요.", file=sys.stderr)
            return 3
        targets = [(feedback, out_dir / f"{data.PDF_PREFIX}_질문별피드백.pdf"),
                   (concepts, out_dir / f"{data.PDF_PREFIX}_개념노트.pdf")]
        for source, target in targets:
            to_pdf(chrome, source, target)
            print(f"pdf → {target}")
    print(f"ok → {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
