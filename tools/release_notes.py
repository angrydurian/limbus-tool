"""홈 '업데이트 소식' 카드 만들기 (v0.8): 지난 버전 데이터와 지금 데이터를 비교해 data/changelog.json 맨 앞에 새 버전 카드를 넣는다.
사용 (저장소 맨 위에서, 버전을 올릴 때 embed_db.py보다 먼저):
  python3 -I tools/release_notes.py v0.8 [2026-12-08]   새 버전 카드 (같은 버전을 다시 돌리면 그 카드를 다시 만든다)
  python3 -I tools/release_notes.py --baseline v0.7     비교 기준만 지금 데이터로 맞춤 (카드 없음)
  python3 -I tools/release_notes.py --info [2026-12-09] '신규 인격 정보' 카드 (2026-12-09): 인격·E.G.O만 넣을 때. 버전은 그대로,
                                                        카드에는 버전 대신 '신규 인격 정보'와 날짜가 붙는다 (같은 날 다시 돌리면 다시 만든다)
카드 내용
  identities / egos: 추가·수정·삭제된 인격·E.G.O ({id, sinner, name})
  gifts: 추가·수정된 기프트 이름
  events: data/events.json에서 아직 어느 버전에도 안 들어간 이벤트 (이슈 양식 '이벤트'로 넣음)"""
import datetime, hashlib, json, sys

CL = "data/changelog.json"
EV = "data/events.json"


def h(x):
    return hashlib.sha1(json.dumps(x, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:10]


def snapshot():
    snap = {}
    for n in ("identities", "egos"):
        snap[n] = {x["id"]: h(x) + "|" + f'{x.get("sinner")}|{x.get("name")}' for x in json.load(open(f"data/db/{n}.json", encoding="utf8"))[n]}  # 해시|수감자|이름 (삭제됐을 때 이름 표시용)
    snap["gifts"] = {g["name"]: h(g) for g in json.load(open("gifts/gifts.json", encoding="utf8"))["gifts"]}
    return snap


def load(p, empty):
    try:
        return json.load(open(p, encoding="utf8"))
    except FileNotFoundError:
        return empty


def save(p, d):
    json.dump(d, open(p, "w", encoding="utf8"), ensure_ascii=False, indent=1)


cl = load(CL, {"about": "홈 '업데이트 소식' 원본. tools/release_notes.py가 만든다. snapshot은 비교용", "releases": [], "snapshot": None})
args = sys.argv[1:]
now = snapshot()

if args and args[0] == "--baseline":
    cl["snapshot"] = {"version": args[1], **now}
    save(CL, cl)
    print("비교 기준:", args[1], {k: len(v) for k, v in now.items()})
    sys.exit()

info = bool(args) and args[0] == "--info"
if info:
    args = args[1:]
    ver = (cl.get("snapshot") or {}).get("version")  # 버전은 그대로
    date = args[0] if args else datetime.date.today().isoformat()
else:
    ver = args[0]
    date = args[1] if len(args) > 1 else datetime.date.today().isoformat()
tag = f"info-{date}" if info else ver  # 이벤트 release 표시·같은 카드 찾기용
if not cl.get("snapshot"):
    sys.exit("비교 기준이 없어요. 먼저 --baseline 으로 지난 버전 기준을 만들어 주세요.")
ev = load(EV, {"about": "신규 이벤트. 이슈 양식 '이벤트'로 넣는다. release는 이 이벤트가 들어간 버전", "events": []})
top = cl["releases"][0] if cl["releases"] else None
if top and (top.get("kind") == "info" and info and top.get("date") == date or not info and not top.get("kind") and top["version"] == ver):  # 같은 버전을 다시 만들면: 기준을 되돌리고 이벤트도 풀어 줌
    cl["releases"].pop(0)
    cl["snapshot"] = cl.pop("prev_snapshot", cl["snapshot"])
    for e in ev["events"]:
        if e.get("release") == tag:
            e["release"] = None
base = cl["snapshot"]

cur = {n: {x["id"]: x for x in json.load(open(f"data/db/{n}.json", encoding="utf8"))[n]} for n in ("identities", "egos")}
card = {"version": ver, "date": date}
if info:
    card.update(kind="info", label="신규 인격 정보")
for n in ("identities", "egos"):
    old, new = base.get(n, {}), now[n]
    pick = lambda i: {"id": i, "sinner": cur[n][i].get("sinner"), "name": cur[n][i].get("name")}
    part = {"added": [pick(i) for i in new if i not in old],
            "changed": [pick(i) for i in new if i in old and old[i].split("|")[0] != new[i].split("|")[0]],
            "removed": [dict(zip(("id", "sinner", "name"), [i] + (old[i].split("|", 2)[1:] or [None, None]))) for i in old if i not in new]}
    card[n] = {k: v for k, v in part.items() if v}
old, new = base.get("gifts", {}), now["gifts"]
card["gifts"] = {k: v for k, v in {"added": [g for g in new if g not in old],
                                   "changed": [g for g in new if g in old and old[g] != new[g]]}.items() if v}
card["events"] = []
for e in ev["events"]:
    if not e.get("release"):
        e["release"] = tag
        card["events"].append({k: e[k] for k in ("name", "start", "end", "link", "note") if e.get(k)})
cl["releases"].insert(0, card)
cl["prev_snapshot"] = base
cl["snapshot"] = {"version": ver, **now}
save(CL, cl)
save(EV, ev)
cnt = lambda d: sum(len(v) for v in d.values())
print(f"{card.get('label', ver)} ({date}) 인격 {cnt(card['identities'])} · E.G.O {cnt(card['egos'])} · 기프트 {cnt(card['gifts'])} · 이벤트 {len(card['events'])}")
