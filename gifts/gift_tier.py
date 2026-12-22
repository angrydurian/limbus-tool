"""기프트 범용 티어 넣기 (2026-12-22)
'그 키워드 덱이 아니어도 챙길 만한가'에 대한 사용자 개인 티어(SS/S/A/B/C)를 gifts/gifts.json의 pick_tier에 넣는다.
사용 (저장소 맨 위에서): python3 -I gifts/gift_tier.py 티어파일.txt
티어 파일 한 줄 = '티어: 이름, 이름, ...'  (예: 'S: 가시밭길, 메트로놈')
- 이름 뒤에 '(메모)'를 붙이면 pick_note에 들어간다. 예: 'A: 메트로놈(속도 덱 아니어도 좋음)'
- '-: 이름'이면 티어를 지운다. 파일에 없는 기프트는 그대로 둔다.
- 없는 이름은 넣지 않고 비슷한 이름을 알려 준다."""
import json, re, sys, difflib, collections

TIERS = ["SS", "S", "A", "B", "C"]
P = "gifts/gifts.json"
raw = open(P, encoding="utf8").read()
D = json.loads(raw)
by = {g["name"]: g for g in D["gifts"]}
nk = lambda s: re.sub(r"\s+", "", s)
byk = {nk(n): g for n, g in by.items()}
ok, bad = collections.Counter(), []
for no, line in enumerate(open(sys.argv[1], encoding="utf8"), 1):
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    m = re.match(r"^(SS|[SABC]|-)\s*[:：]\s*(.*)$", line, re.I)
    if not m:
        bad.append(f"{no}줄: '티어: 이름, …' 모양이 아님 → {line[:40]}")
        continue
    t = m.group(1).upper()
    for item in [x.strip() for x in re.split(r"[,，、]\s*(?![^()]*\))", m.group(2)) if x.strip()]:
        mm = re.match(r"^(.*?)\s*(?:\((.*)\))?$", item)
        name, note = mm.group(1).strip(), (mm.group(2) or "").strip()
        g = by.get(name) or byk.get(nk(name))
        if not g:
            near = difflib.get_close_matches(name, list(by), n=3, cutoff=0.5)
            bad.append(f"{no}줄: 없는 이름 '{name}'" + (f" → 혹시 {', '.join(near)}?" if near else ""))
            continue
        if t == "-":
            g.pop("pick_tier", None); g.pop("pick_note", None)
        else:
            g["pick_tier"] = t
            if note:
                g["pick_note"] = note
        ok[t] += 1
open(P, "w", encoding="utf8").write(json.dumps(D, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
now = collections.Counter(g.get("pick_tier") for g in D["gifts"] if g.get("pick_tier"))
print("이번에 넣음:", " · ".join(f"{t} {ok[t]}" for t in TIERS + ["-"] if ok[t]) or "없음")
print("지금 티어:", " · ".join(f"{t} {now[t]}" for t in TIERS if now[t]) or "없음")
for b in bad:
    print("확인:", b)
