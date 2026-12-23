"""기프트 범용 티어 초안 (2026-12-23)
gifts/tier_rules.json 규칙으로, 사용자가 아직 티어(pick_tier)를 정하지 않은 기프트에 초안(tier_draft)을 매긴다.
사용자 규칙: 기본 C / 위력 증가가 들어가면 기본 A / 나머지는 사용자 답에서 읽은 규칙 / 30개마다 점검 / 애매하면 즉시 멈춤.
사용 (저장소 맨 위에서):
  python3 -I gifts/gift_tier_draft.py --check      사용자가 정한 티어와 규칙 결과 비교 (규칙 점검)
  python3 -I gifts/gift_tier_draft.py              다음 10개에 초안. 애매한 기프트를 만나면 그 앞까지만 넣고 멈춤
  python3 -I gifts/gift_tier_draft.py --n 10       개수 바꾸기
  python3 -I gifts/gift_tier_draft.py --hold 이름   애매한 기프트를 보류(tier_draft='?')해서 건너뜀
  python3 -I gifts/gift_tier_draft.py --reset      초안을 모두 지움 (규칙을 크게 바꿨을 때)
넣는 칸: tier_draft(초안 티어), tier_draft_why(맞은 규칙). 덱별 티어 초안은 매기지 않는다(사용자만). 사용자 티어(pick_tier·deck_tier)는 건드리지 않는다.
판단 순서: judged(Claude 수치 판정) → 저주·변하는 기프트 → '예외', 코스트·상점 비용 → '크레딧' (티어 대신) / 소속 전용 → F / 처치·랜덤 → C (위력 증가가 있어도) / 키워드 스킬 의존 → C, 그 키워드 덱 A (위력 증가가 있어도. 키워드 공급만 더 있으면 B) /
           위력 증가·키워드 공급·부활 → A / 상황 한정 → B / 그 외 기본 C. 초안은 max(A)보다 높게 매기지 않는다."""
import json, re, sys, collections

P = "gifts/gifts.json"
raw = open(P, encoding="utf8").read()
D = json.loads(raw)
CFG = json.load(open("gifts/tier_rules.json", encoding="utf8"))
RULES = [dict(r, rx=[re.compile(p) for p in r["patterns"]]) for r in CFG["rules"]]
ORDER = ["SS", "S", "A", "B", "C", "D", "F"]
args = sys.argv[1:]


def opt(name, default=None):
    return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else default


KW = {x["name"]: x for x in json.load(open("keywords/keywords.json", encoding="utf8"))["keywords"] if x.get("category") == "고유" and x.get("desc") and len(x["name"]) >= 2}


def text(g):
    """효과 문장 + 그 안에 나오는 전용 키워드의 설명 (참선 → '수치당 가하는 피해량 +1%')"""
    t = " ".join(g["effects"].get("base") or [])
    extra = [" ".join(k["desc"]) for n, k in KW.items() if n in t]
    return t + (" ‖ " + " / ".join(extra) if extra else "")


def judge(g):
    """→ (티어 또는 None=애매, 맞은 규칙 id 목록, 덱별 초안, 애매한 이유)"""
    j = CFG.get("judged", {}).get(g["name"])
    if j:  # Claude가 수치를 보고 판정한 것 (규칙보다 먼저)
        return j["t"], ["수치 판정: " + j["why"]], dict(j.get("deck", {})), None
    t = text(g)
    hit = {}
    for r in RULES:
        for x in r["rx"]:
            m = x.search(t)
            if m:
                hit[r["id"]] = (r, m)
                break
    kinds = {r["kind"]: (r, m) for r, m in hit.values()}
    if "label" in kinds:  # 티어 대신 이름표: 예외(저주·변하는 기프트), 크레딧
        return kinds["label"][0]["tier"], list(hit), {}, None
    if "ask" in kinds and "keyword" not in kinds and "only" not in kinds:  # 아직 사용자 규칙이 없는 종류 → 멈추고 물어봄
        return None, list(hit), {}, f"'{kinds['ask'][0]['id']}' — {kinds['ask'][0]['why']}"
    ids = [i for i in hit if hit[i][0]["kind"] != "ask"]
    deck = {}
    if "only" in kinds:
        r, m = kinds["only"]
        if m.groups():
            deck[re.sub(r"\s*(소속|인격).*$", "", m.group(1)).strip()] = None
        return r["tier"], ids, deck, None
    if "cap" in kinds:
        return kinds["cap"][0]["tier"], ids, deck, None
    if "keyword" in kinds:
        ups = [r for r, m in hit.values() if r["kind"] == "up"]
        if ups and all(r["id"] == "키워드 공급" for r in ups):
            if g.get("keyword"):
                deck[g["keyword"]] = kinds["keyword"][0].get("deck_tier")
            return "B", ids, deck, None  # 키워드 스킬이 있어야 하지만 키워드를 더 줌 (극독성 외피)
        # 키워드 스킬 의존 + 위력 증가 등 → 범용 C, 그 키워드 덱 A (사용자 결정 2026-12-23, 고목 함정)
        r = kinds["keyword"][0]
        if g.get("keyword"):
            deck[g["keyword"]] = None
        return r["tier"], ids, deck, None
    ups = [r for r, m in hit.values() if r["kind"] == "up"]
    if ups and all(r["id"] == "키워드 공급" for r in ups) and "파열 위력만 공급" in hit:
        return "B", ids, deck, None  # 파열 위력만 주는 공급은 B (장미 면류관)
    best = [r for r, m in hit.values() if r["kind"] in ("up", "mid")]
    if best:
        tier = min((r["tier"] for r in best), key=ORDER.index)
    elif g.get("source") == "한정" and "limited_low" in CFG:
        return CFG["limited_low"]["tier"], ["테마팩 전용 + 효율 낮음"], deck, None
    else:
        tier = CFG["base"]
    if ORDER.index(tier) < ORDER.index(CFG["max"]):
        tier = CFG["max"]
    return tier, ids, deck, None


def save():
    open(P, "w", encoding="utf8").write(json.dumps(D, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))


G = D["gifts"]
if "--check" in args:
    same = 0
    rows = []
    for g in G:
        if not g.get("pick_tier"):
            continue
        tier, ids, deck, amb = judge(g)
        cap = g["pick_tier"] if ORDER.index(g["pick_tier"]) >= ORDER.index(CFG["max"]) else CFG["max"]  # 초안은 A까지라 SS·S는 A면 맞음
        ok = tier == cap
        same += ok
        rows.append(f"{'○' if ok else '✗'} {g['name']}: 사용자 {g['pick_tier']} / 규칙 {tier or '애매'} ({', '.join(ids) or '기본'}){' — ' + amb if amb else ''}")
    print("\n".join(rows))
    print(f"맞음 {same} / {len(rows)} (SS·S는 초안 최대 A라서 A면 맞음으로 셈)")
    sys.exit()
if "--reset" in args:
    for g in G:
        for k in ("tier_draft", "tier_draft_why", "deck_tier_draft"):
            g.pop(k, None)
    save()
    print("초안을 모두 지웠어요")
    sys.exit()
if "--hold" in args:
    n = opt("--hold")
    g = next((g for g in G if g["name"] == n), None)
    if not g:
        sys.exit(f"없는 이름: {n}")
    g["tier_draft"], g["tier_draft_why"] = "?", ["보류"]
    save()
    print(f"보류: {n}")
    sys.exit()
N = int(opt("--n", 10))  # 사용자 요청 2026-12-23: 10개마다 보고·점검
todo = [g for g in G if not g.get("pick_tier") and not g.get("tier_draft")]
done, use = [], collections.Counter()
stop = None
for g in todo[:N]:
    tier, ids, deck, amb = judge(g)
    if tier is None:
        stop = (g, ids, amb)
        break
    g["tier_draft"], g["tier_draft_why"] = tier, ids or ["기본"]
    g.pop("deck_tier_draft", None)  # 덱별 티어 초안은 매기지 않음 (사용자 결정 2026-12-23)
    done.append(g)
    use.update(ids or ["기본"])
save()
print(f"이번 초안 {len(done)}개:", " · ".join(f"{t} {sum(1 for g in done if g['tier_draft'] == t)}" for t in ORDER if any(g['tier_draft'] == t for g in done)))
print("맞은 규칙:", " · ".join(f"{k} {v}" for k, v in use.most_common()))
for g in done:
    print(f"  {g['tier_draft']} {g['name']} ({g['keyword'] or '-'}) ← {', '.join(g['tier_draft_why'])}" + (f" | 덱 {g['deck_tier_draft']}" if g.get("deck_tier_draft") else ""))
left = len([g for g in G if not g.get("pick_tier") and not g.get("tier_draft")])
if stop:
    g, ids, amb = stop
    print(f"\n멈춤 (애매함): {g['name']} ({g['keyword'] or '-'}, {g['tier']}) — {amb}")
    print("  효과:", text(g)[:300])
    print("  → 규칙을 고치거나, 사용자 티어를 넣거나, --hold로 보류한 뒤 다시 돌리세요.")
print(f"\n남은 기프트 {left}개 (사용자 티어 {sum(1 for g in G if g.get('pick_tier'))}개, 초안 {sum(1 for g in G if g.get('tier_draft'))}개)")
