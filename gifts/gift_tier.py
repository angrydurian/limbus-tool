"""기프트 범용 티어 넣기 (2026-12-22)
'그 키워드 덱이 아니어도 챙길 만한가'에 대한 사용자 개인 티어(SS/S/A/B/C/D/F)를 gifts/gifts.json의 pick_tier에 넣는다.
사용 (저장소 맨 위에서): python3 -I gifts/gift_tier.py 티어파일.txt
티어 파일 한 줄 = '티어: 이름, 이름, ...'  (예: 'S: 가시밭길, 메트로놈')
- 이름 뒤에 '(메모)'를 붙이면 pick_note에 들어간다. 예: 'A: 메트로놈(속도 덱 아니어도 좋음)'. '이름()'처럼 비우면 메모를 지우고, 괄호가 없으면 메모는 그대로 둔다.
- '-: 이름'이면 티어를 지운다. 파일에 없는 기프트는 그대로 둔다.
- 없는 이름은 넣지 않고 비슷한 이름을 알려 준다.
덱별 티어 (2026-12-22): 줄 앞에 덱 이름을 쓰면 그 덱에서의 티어를 deck_tier에 넣는다. 범용 티어(pick_tier)와 따로다.
- '관통 A: 부러진 창날(관통 스킬이 많으면 크리티컬 피해 증가가 큼)' → deck_tier = {"관통": {"t": "A", "note": "…"}}
- 덱 이름은 아무 말이나 된다(화상·관통 같은 키워드, 시지프·검계 같은 소속 등). '관통덱'처럼 '덱'을 붙여도 같은 덱으로 본다.
- '관통 -: 이름'이면 그 덱 티어만 지운다."""
import json, re, sys, difflib, collections

TIERS = ["SS", "S", "A", "B", "C", "D", "F"]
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
    m = re.match(r"^(?:(.+?)\s+)?(SS|[SABCDF]|-)\s*[:：]\s*(.*)$", line, re.I)
    if not m:
        bad.append(f"{no}줄: '티어: 이름, …' 모양이 아님 → {line[:40]}")
        continue
    deck, t, rest = (m.group(1) or "").strip(), m.group(2).upper(), m.group(3)
    deck = re.sub(r"\s*덱$", "", deck)
    for item in [x.strip() for x in re.split(r"[,，、]\s*(?![^()]*\))", rest) if x.strip()]:
        mm = re.match(r"^(.*?)\s*(?:\((.*)\))?$", item)
        name, note = mm.group(1).strip(), (mm.group(2) or "").strip()
        clear = mm.group(2) is not None and not note  # '이름()' = 메모 지우기
        g = by.get(name) or byk.get(nk(name))
        if not g:
            near = difflib.get_close_matches(name, list(by), n=3, cutoff=0.5)
            bad.append(f"{no}줄: 없는 이름 '{name}'" + (f" → 혹시 {', '.join(near)}?" if near else ""))
            continue
        if deck:
            dt = g.setdefault("deck_tier", {})
            if t == "-":
                dt.pop(deck, None)
            else:
                old = dt.get(deck, {}).get("note")
                dt[deck] = dict({"t": t}, **({"note": note or old} if (note or old) and not clear else {}))
            if not dt:
                g.pop("deck_tier")
            ok[deck + " " + t] += 1
            continue
        if t == "-":
            g.pop("pick_tier", None); g.pop("pick_note", None)
        else:
            g["pick_tier"] = t
            if note:
                g["pick_note"] = note
            elif clear:
                g.pop("pick_note", None)
        ok[t] += 1
open(P, "w", encoding="utf8").write(json.dumps(D, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
now = collections.Counter(g.get("pick_tier") for g in D["gifts"] if g.get("pick_tier"))
print("이번에 넣음:", " · ".join(f"{t} {ok[t]}" for t in TIERS + ["-"] if ok[t]) or "없음")
print("지금 티어:", " · ".join(f"{t} {now[t]}" for t in TIERS if now[t]) or "없음")
dk = collections.Counter(d for g in D["gifts"] for d in g.get("deck_tier", {}))
print("덱별 티어:", " · ".join(f"{d} {n}" for d, n in dk.most_common()) or "없음", "| 이번:", " · ".join(f"{k} {v}" for k, v in ok.items() if " " in k) or "없음")
for b in bad:
    print("확인:", b)
