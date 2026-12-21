"""키워드 설명을 사이트에 넣는다 (2026-12-21)
keywords/keywords.json → limbus-tool.html의 `const KW_INFO=` 줄을 바꾼다.
사용 (저장소 맨 위에서): python3 -I tools/embed_keywords.py
KW_INFO 한 항목: {c: 분류, d: 설명[], n: 기타[], s: 지원[], a: 다른 표기[], v: {그림 이름: {d: 설명[]}}}
keywords.json에서 뺀 키워드는 아이콘(ICONS)에서도 지운다."""
import json, re

src = json.load(open("keywords/keywords.json", encoding="utf8"))["keywords"]
src = [x[1] if isinstance(x, list) else x for x in src]


def conv(e):
    o = {"c": e["category"], "d": e["desc"]}
    if e.get("note"):
        o["n"] = e["note"]
    if e.get("support"):
        o["s"] = e["support"]
    if e.get("aliases"):
        o["a"] = e["aliases"]
    if e.get("variant_desc"):
        o["v"] = {k: {"d": v["desc"]} for k, v in e["variant_desc"].items()}
    return o


info = {e["name"]: conv(e) for e in sorted(src, key=lambda e: e["name"])}
p = "limbus-tool.html"
html = open(p, encoding="utf8").read()
pat = re.compile(r"^const KW_INFO=(.*);$", re.M)
m = pat.search(html)
if not m:
    raise SystemExit("KW_INFO 줄을 못 찾음")
old = json.loads(m.group(1))
html = html[:m.start()] + "const KW_INFO=" + json.dumps(info, ensure_ascii=False, separators=(",", ":")) + ";" + html[m.end():]
gone = [n for n in old if n not in info]
for n in gone:  # 아이콘 줄: '"이름": "data:…"' 항목 지우기
    html, k = re.subn(r'(?:, )?"' + re.escape(n) + r'": "data:[^"]*"', "", html, count=1)
    print("뺀 키워드:", n, "(아이콘 지움)" if k else "(아이콘 없음)")
open(p, "w", encoding="utf8").write(html)
print("KW_INFO", len(info), "개 · 설명 있음", sum(1 for v in info.values() if v["d"]))
