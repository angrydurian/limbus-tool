"""딜 계산기 규칙을 사이트에 넣는다 (2026-12-15)
data/calc/skill_rules.json (tools/skill_calc.py가 만듦) → limbus-tool.html의 `const SKILL_RULES=`, `const CALC_ID=` 줄을 바꾼다.
사용 (저장소 맨 위에서): python3 -I tools/skill_calc.py && python3 -I tools/embed_calc.py
규칙 한 줄: [src, 문장번호, 조건, [효과…], 윗줄, 확률, 둘중하나, 가중치형 횟수, 사용자기본값{on,n}, 대신하는 규칙 번호[], 정보{lab,kind,prev}]
효과 하나: [t, v, 비례, 최대, 마지막코인, 치명타만, 단위, 변환피해%, 재사용때만, 추가피해유형, 그 코인에만]"""
import json, re

src = json.load(open("data/calc/skill_rules.json", encoding="utf8"))


def E(e):
    return [e["t"], e["v"], 1 if e.get("per") else 0, e.get("max"), 1 if e.get("last") else 0, 1 if e.get("crit") else 0,
            e.get("unit"), e.get("dmg"), 1 if e.get("reuse_only") else 0, e.get("dtype"), 1 if e.get("coin_only") else 0]


def C(r):
    return [r["src"], r["i"], r["cond"], [E(e) for e in r["eff"]], r.get("ctx"), 1 if r.get("prob") else 0, 1 if r.get("excl") else 0,
            r.get("wt"), r.get("set"), r.get("rep"), r.get("meta")]


rules = {k: {s: [C(r) for r in rs] for s, rs in d.items()} for k, d in src["rules"].items()}
lines = {"SKILL_RULES": rules, "CALC_ID": src.get("ids", {})}
p = "limbus-tool.html"
html = open(p, encoding="utf8").read()
for name, val in lines.items():
    line = "const " + name + "=" + json.dumps(val, ensure_ascii=False, separators=(",", ":")) + ";"
    pat = re.compile(r"^const " + name + r"=.*$", re.M)
    if not pat.search(html):
        raise SystemExit(name + " 줄을 못 찾음")
    html = pat.sub(lambda m: line, html, count=1)
    print(name, len(line), "글자")
open(p, "w", encoding="utf8").write(html)
