"""기프트 역할 자동 분류 (2026-12-22)
gifts/role_rules.json 규칙으로 gifts/gifts.json 각 기프트에 role(역할 목록)을 넣고, 확인용 gifts/gift_roles.md를 만든다.
사용 (저장소 맨 위에서): python3 -I gifts/gift_roles.py
- 효과 문장은 base(강화 전)만 본다.
- role_fix(사람이 정한 역할 목록)가 있으면 규칙 대신 그걸 쓴다. 고칠 때는 role_fix를 넣거나 role_rules.json을 고친다."""
import json, re, collections

P = "gifts/gifts.json"
raw = open(P, encoding="utf8").read()
D = json.loads(raw)
R = json.load(open("gifts/role_rules.json", encoding="utf8"))["rules"]
rx = [(r["role"], [re.compile(p) for p in r["patterns"]]) for r in R]
ORDER = [r["role"] for r in R] + ["기타"]


def roles(g):
    if g.get("role_fix"):
        return g["role_fix"]
    t = " ".join(g["effects"].get("base") or [])
    out = [name for name, ps in rx if any(p.search(t) for p in ps)]
    return out or ["기타"]


for g in D["gifts"]:
    g["role"] = roles(g)
open(P, "w", encoding="utf8").write(json.dumps(D, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))

cnt = collections.Counter(r for g in D["gifts"] for r in g["role"])
md = ["# 기프트 역할 (자동 분류 확인용)", "", "`python3 -I gifts/gift_roles.py`가 만든다. 규칙: `gifts/role_rules.json`. 사람이 고친 것은 gifts.json의 `role_fix`.", "",
      " · ".join(f"{r} {cnt[r]}" for r in ORDER if cnt[r]), ""]
for r in ORDER:
    gs = sorted([g for g in D["gifts"] if r in g["role"]], key=lambda g: (g["keyword"] or "~", g["name"]))
    if not gs:
        continue
    md += [f"## {r} ({len(gs)})", "", "| 기프트 | 키워드 | 다른 역할 | 효과 (앞부분) |", "|---|---|---|---|"]
    for g in gs:
        eff = " / ".join(g["effects"].get("base") or [])
        eff = eff[:70] + ("…" if len(eff) > 70 else "")
        md.append(f"| {g['name']}{' ✎' if g.get('role_fix') else ''} | {g['keyword'] or '-'} | {', '.join(x for x in g['role'] if x != r) or '-'} | {eff.replace('|', '/')} |")
    md.append("")
open("gifts/gift_roles.md", "w", encoding="utf8").write("\n".join(md))
print(" · ".join(f"{r} {cnt[r]}" for r in ORDER if cnt[r]), f"(기프트 {len(D['gifts'])}개)")
