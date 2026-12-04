"""{N}회차({YYYY-MM-DD}) 모의면접 정리 데이터. scripts/goodnotes_pdf.py가 읽는다.

이 파일은 빈 틀이다. 복사해서 {…}를 채운다. 형식·작성 규칙은 references/goodnotes-pdf.md.
python3 -I <스킬>/scripts/goodnotes_pdf.py interview-notes/goodnotes/rounds/<이 파일>.py --pdf
"""

DOC_LABEL = "{표시 이름} · {N}회차 모의면접"        # 모든 쪽 머리말
DATE = "{YYYY-MM-DD}"
PDF_PREFIX = "{표시 이름}_{N}회차"                 # → {PDF_PREFIX}_질문별피드백.pdf, {PDF_PREFIX}_개념노트.pdf
OUT_DIR = "{지원자}_{N}회차"                                # interview-notes/goodnotes/ 기준 출력 폴더

COVER_SUB = "{지원 포지션} 면접 연습 · {면접 재료(이력서·과제명)}"
COVER_FACTS = [
    ("설정", "{시간} · {모드(필수 레벨)} · {피드백 타이밍} · 질문 {M}개"),
    ("판정", "{판정} · 종합 {점수} / 5 (기술군 {x} · 커뮤니케이션 {y} · 성장 {z})"),
    ("한 줄 평", "{리포트 총평의 한 줄 평}"),
]
CONCEPT_SUB = "면접에서 막히거나 얕았던 개념 {K}개"
REVIEW_ORDER = "① {개념 1} → ② {개념 2}"

# 각 질문: qn, tag(깊이·단계), kw(손글씨 키워드), q, ans, good, bad, model, kind('say'|'tip'), code·label·extra·model_list(선택)
# 섹션: id, project, topic(오프닝·클로징은 None), meta, items, summary, qrange(선택: 번호가 이어지지 않을 때)

SECTIONS = [
    {
        "id": "opening", "project": "오프닝", "topic": None,
        "meta": "자기소개와 지원 동기",
        "items": [
            dict(qn="Q1", tag="오프닝 · 진입", kw="{손글씨 키워드}", q="{질문}",
                 ans="{지원자 답변 요약}",
                 good="{좋았던 점}",
                 bad="{아쉬운 점}",
                 model="{다음엔 이렇게 — 실제 경험·수치는 [실제 값]처럼 비워 둔다}",
                 kind="say"),
        ],
        "summary": "{소주제 총평}",
    },
    {
        "id": "topic-1a", "project": "프로젝트 1 · {프로젝트 이름}", "topic": "1-A {소주제 이름}",
        "meta": "목표 {L4~L5} → {도달 레벨 요약}",
        "items": [
            dict(qn="Q2–4", tag="L3 · 원리 하강 → 힌트 · CS", kw="{키워드}",
                 q="{첫 질문} / {꼬리질문} / {꼬리질문}",
                 ans="{첫 답} → {다음 답} → {다음 답}",
                 good="{좋았던 점}",
                 bad="{아쉬운 점}",
                 code="{선택: SQL·의사코드. 한 줄은 짧게}",
                 model="{다음엔 이렇게}",
                 kind="say"),
            dict(qn="Q5", tag="L4 · 실패", kw="{키워드}", q="{질문}",
                 ans="{답변 요약}",
                 good="{정확했던 점}",
                 bad=None,
                 model="{더 단단하게 만드는 한두 문장}",
                 kind="say", label="덧붙이면"),
        ],
        "summary": "{소주제 총평}",
    },
]


# ───────────────────────── 개념 노트 데이터 ─────────────────────────

CONCEPTS = [
    dict(id="concept-1", title="{개념 이름}", related="관련 질문 Q{a}–{b} | {신규 또는 이월 n}",
         definition="{한 줄 정의}",
         why="{이 면접에서 왜 걸렸나 — 실제 답변과 연결}",
         principles=[
             "{핵심 원리 1}",
             "{핵심 원리 2}",
             "{핵심 원리 3}",
         ],
         answer="{면접에서 이렇게 답했으면}",
         refs="{더 볼 것}"),
]
