"""딜 계산기용 인격 스킬 조건 효과 추출 (2026-12-10, database 브랜치 시험판)
data/db/identities.json의 스킬 fx·cf 문장에서 위력·피해 효과를 뽑아 data/calc/skill_rules.json을 만든다.
사용 (저장소 맨 위에서): python3 -I tools/skill_calc.py   → 결과 개수와 결과 보고(data/calc/skill_rules_fail.md)
효과 t: power(최종·기본·스킬 위력) / coin(코인 위력) / clash(합 위력) / dmg(피해량 %) / lv(공격 레벨)
        reuse(이 코인 v회 재사용) / convert(코인 위력 증가 1당 최종 위력 v, 피해량 dmg%로 바꿈)
        extra(이 코인 최종 피해량의 v%만큼 추가 피해, 물리 내성(dtype, 없으면 스킬 속성)·죄악 내성만 다시 적용) / flat(추가 피해 +v, 고정)
  v: 1회 값(부호 포함), per: 비례형('N당', '(…× N)', '…만큼'), max: (최대 M) — 고점은 비례형이면 max까지 적용
규칙 하나: {src:'fx'|코인번호, i:문장 순서, text, cond(조건 글), eff:[…], ctx?(윗줄: '- …'로 시작하는 줄의 조건), prob?(확률 효과),
          rep?(이 규칙이 '대신'하는 규칙 번호), meta?(손으로 넣은 효과: lab, kind, prev(지난 턴), tg(대상 수))}
인격별 보정·패시브는 data/calc/calc_patch.json (2026-12-15). 사이트에 넣기: python3 -I tools/embed_calc.py"""
import json, re, collections

T = r"(최종 위력|기본 위력|스킬 위력|코인 위력|코인의 위력|합 위력|피해량|공격 레벨)"
TGT = {"최종 위력": "power", "기본 위력": "power", "스킬 위력": "power", "코인 위력": "coin", "코인의 위력": "coin", "합 위력": "clash", "피해량": "dmg", "공격 레벨": "lv", "위력": "power"}
EFF = re.compile(T + r"\s*([+-])\s*(\d+(?:\.\d+)?)\s*(%?)")                                   # '피해량 +10%'
FORMULA = re.compile(T + r"\s*([+-])\s*\(")                                                    # '피해량 +(…)%'
EFF2 = re.compile(T + r"(?:이|가)?\s*(\d+(?:\.\d+)?)\s*(%?)\s*(증가|감소)")                     # '피해량이 6% 증가'
MANCH = re.compile(r"만큼\s*(?:이 (?:코인|스킬)의\s*)?(최종 위력|기본 위력|스킬 위력|코인 위력|합 위력|피해량|공격 레벨|위력)(?:이|가)?\s*(증가|감소)")  # '(…)만큼 피해량이 증가'
PAREN = re.compile(r"(최종 위력|기본 위력|코인 위력|합 위력|피해량)\s*(증가|감소)\s*\(")      # '피해량 증가 (합 횟수 1당 +5%, 최대 50%)'
REUSE = re.compile(r"코인\s*(\d+)\s*회 재사용")
REUSE2 = re.compile(r"(?<!스킬 )(?:이 )?코인\s*재사용(?! 시)")  # '이 코인 재사용 (스킬당 2회)', '확률로 코인 재사용'
REUSE_N = re.compile(r"(?:스킬\s*당|턴\s*당|최대)\s*(?:최대\s*)?(\d+)\s*회")
# '이 코인 최종 피해량의 25%만큼 참격 피해', '(얽힘 × 2)%만큼', '피해량 10% 만큼 추가 피해' (체력 회복·얻음은 아님)
EXTRA = re.compile(r"피해량(?:의)?\s*(?:\(([^()]*)\)|(\d+(?:\.\d+)?))\s*%?\s*만큼\s*(?:모든 공격 대상에게\s*)?(?:추가\s*)?(참격|관통|타격)?\s*(?:추가\s*)?피해(?![량를])")
FLAT = re.compile(r"추가\s*(?:참격|관통|타격)?\s*피해\s*\+?\s*(\d+)(?!\s*%)")              # '추가 피해 +3', '추가 타격 피해 5'
CONVERT = re.compile(r"코인 위력이 최종적으로 증가할 때 1당 최종 위력 \+(\d+), 피해량 \+(\d+)%")
ANY = re.compile(T + r"(\s*[+-]|(?:이|가)?\s*\d+(?:\.\d+)?\s*%?\s*(증가|감소))|" + MANCH.pattern + "|" + PAREN.pattern + "|" + REUSE.pattern + "|" + REUSE2.pattern + "|" + EXTRA.pattern + "|" + FLAT.pattern)
MAX = re.compile(r"최대\s*(\d+(?:\.\d+)?)\s*%?")
RATE = re.compile(r"당\s*\+?\s*(\d+(?:\.\d+)?)\s*%?")
TAG = re.compile(r"^\s*(\[[^\]]*\]\s*)+")
# 계산과 상관없는 문장
SKIP = [(re.compile(r"다음 턴"), "다음 턴 효과"), (re.compile(r"받는 피해량"), "받는 피해(수비 쪽)"),
        (re.compile(r"아군(?:의|에게|이|은|들)"), "아군 대상 효과"), (re.compile(r"흐트러짐 피해량"), "흐트러짐 피해")]


def num(s):
    v = float(s)
    return int(v) if v == int(v) else v


def parse(text):
    """문장 → (eff 목록, 조건, 실패 이유)"""
    for p, why in SKIP:
        if p.search(text):
            return None, None, why
    m = CONVERT.search(text)
    if m:  # 검지 아비 Furioso-Replica
        return [{"t": "convert", "v": num(m.group(1)), "dmg": num(m.group(2)), "per": False, "max": None}], TAG.sub("", text[:m.start()]).strip(" ,"), None
    effs = []
    ms = [(m, m.groups()) for m in EFF.finditer(text)] + [(m, (m.group(1), "+" if m.group(4) == "증가" else "-", m.group(2), m.group(3))) for m in EFF2.finditer(text)]
    for m, (name, sign, n, pct) in sorted(ms, key=lambda q: q[0].start()):
        t = TGT[name]
        if t == "dmg" and not pct:
            return None, None, "피해량 숫자에 %가 없음"
        v = num(n) * (1 if sign == "+" else -1)
        tier = re.match(r"\s*/\s*\+?\s*(\d+(?:\.\d+)?)", text[m.end():])
        if tier and re.search(r"\d+\s*/\s*\d+\s*이상", text[:m.start()]):  # '3/5 이상이면, 코인 위력 +1/+2' → 높은 단계 (2026-12-15)
            v = num(tier.group(1)) * (1 if sign == "+" else -1)
        head = text[:m.start()]
        per = bool(re.search(r"(?<!해)(당|마다)(?![가-힣])", head[-40:]))  # '4당', '1% 당', '화상당', '5마다' ('해당'은 아님)
        mx = MAX.search(text[m.end():m.end() + 25])
        effs.append({"t": t, "v": v, "per": per, "max": (num(mx.group(1)) if mx else None), "_at": m.start()})
    for m in FORMULA.finditer(text):  # '피해량 +(소모한 탄환 × 10)%' / '+(…)% (최대 30%)'
        name, sign = m.groups()
        close = text.find(")", m.end())
        mx = MAX.search(text[close:close + 25]) if close > 0 else None
        inner = text[m.end():close] if close > 0 else ""
        k = re.search(r"[×xX*]\s*(\d+(?:\.\d+)?)\s*$", inner)
        if not mx and not k:
            return None, None, "식으로 된 값인데 최대값이 없음"
        v = num(k.group(1)) if k else 1
        effs.append({"t": TGT[name], "v": v * (1 if sign == "+" else -1), "per": True, "max": (num(mx.group(1)) if mx else None),
                     "unit": re.sub(r"\s*[×xX*]\s*\d+(?:\.\d+)?\s*$", "", inner).strip() if k else None, "_at": m.start()})
    for m in MANCH.finditer(text):  # '(적진 주파 × 20)%만큼 피해량이 증가 (최대 100%)', '충전만큼 코인 위력이 증가 (최대 5)'
        name, word = m.groups()
        t = "coin" if name == "위력" and "코인의 위력" in text[m.start():m.end()] else TGT[name]
        expr = re.split(r"[,\]]", text[:m.start()])[-1]
        tail = text[m.end():m.end() + 40]
        k = re.search(r"[×xX*]\s*(\d+(?:\.\d+)?)", expr) or RATE.search(tail)
        mx = MAX.search(tail)
        v = num(k.group(1)) if k else 1
        d = re.search(r"/\s*(\d+)\s*\)?\s*$", expr.strip())
        if d and not k:  # '(가장 높은 공명 수/2)만큼 공격 레벨 증가'
            v = round(1 / int(d.group(1)), 4)
        effs.append({"t": t, "v": v * (1 if word == "증가" else -1), "per": True, "max": (num(mx.group(1)) if mx else None),
                     "unit": re.sub(r"^[\s(]*|[\s)%]*$", "", expr.strip()) or None, "_at": m.start()})
    for m in PAREN.finditer(text):  # '피해량 증가 (합 횟수 1당 +5%, 최대 50%)'
        if any(abs(e["_at"] - m.start()) < 8 for e in effs):
            continue
        name, word = m.groups()
        close = text.find(")", m.end())
        inner = text[m.end():close if close > 0 else None]
        k, mx = RATE.search(inner), MAX.search(inner)
        if not k:
            continue
        effs.append({"t": TGT[name], "v": num(k.group(1)) * (1 if word == "증가" else -1), "per": True, "max": (num(mx.group(1)) if mx else None),
                     "unit": inner.split("당")[0].strip() or None, "_at": m.start()})
    for m in EXTRA.finditer(text):
        inner, n, dt = m.groups()
        tail = text[m.end():m.end() + 30]
        mx = MAX.search(tail)
        e = {"t": "extra", "v": num(n) if n else 1, "per": False, "max": (num(mx.group(1)) if mx else None), "_at": m.start()}
        if dt:  # 관통 추가 피해면 관통 내성을 따름 (사용자 확인 2026-12-10)
            e["dtype"] = dt
        if inner is not None:  # '(얽힘 × 2)' / '(소모값/10)' / '(대상의 화상과 출혈의 합)'
            k, d = re.search(r"[×xX*]\s*(\d+(?:\.\d+)?)\s*$", inner), re.search(r"/\s*(\d+)\s*$", inner)
            e.update(per=True, v=num(k.group(1)) if k else (round(1 / int(d.group(1)), 4) if d else 1),
                     unit=re.sub(r"\s*([×xX*]|/)\s*\d+(?:\.\d+)?\s*$", "", inner).strip())
        elif re.search(r"(?<!해)(당|마다)(?![가-힣])", text[:m.start()][-40:]):  # '바늘 수치 1당 … 1%만큼'
            e["per"] = True
        effs.append(e)
    for m in FLAT.finditer(text):
        effs.append({"t": "flat", "v": int(m.group(1)), "per": False, "max": None, "_at": m.start()})
    for m in REUSE.finditer(text):
        effs.append({"t": "reuse", "v": int(m.group(1)), "per": False, "max": None, "_at": m.start()})
    if not REUSE.search(text) and "재사용이 불가능" not in text and "재사용할 수 없" not in text:
        for m in REUSE2.finditer(text):  # 횟수는 '(스킬당 N회)'·'(최대 N회)'에서, 없으면 1
            k = REUSE_N.search(text[m.end():m.end() + 30])
            mn = re.search(r"\(([^()]*)\)만큼\s*(?:이 )?코인 재사용", text)
            e = {"t": "reuse", "v": int(k.group(1)) if k else 1, "per": False, "max": None, "_at": m.start()}
            if mn:  # '(탐구한 지식 - 1)만큼 코인 재사용 (최대 N회)'
                e.update(per=True, v=1, max=(int(k.group(1)) if k else None), unit=mn.group(1))
            effs.append(e)
    if not effs:
        return None, None, "모양을 못 읽음"
    # '코인 위력 +1 (속도 차이 2당 코인 위력 +1, 최대 2)'처럼 괄호 안이 앞 효과의 자세한 설명이면 앞 것을 뺌
    effs.sort(key=lambda e: e["_at"])
    drop = set()
    for a in range(len(effs)):
        for b in range(a + 1, len(effs)):
            ea, eb = effs[a], effs[b]
            if ea["t"] == eb["t"]:
                seg = text[ea["_at"]:eb["_at"]]
                if "(" in seg and ")" not in seg:
                    drop.add(a)
    effs = [e for k, e in enumerate(effs) if k not in drop]
    each = re.search(r"각각 최대\s*(\d+(?:\.\d+)?)\s*%?\s*,\s*(?:최대\s*)?(\d+(?:\.\d+)?)\s*%?", text)
    if each and len(effs) == 2:  # '(각각 최대 3, 최대 45%)' → 앞 효과 3, 뒤 효과 45 (2026-12-15)
        effs[0]["max"], effs[1]["max"] = num(each.group(1)), num(each.group(2))
    first = min(e["_at"] for e in effs)
    for e in effs:
        e.pop("_at", None)
        if e["t"] == "dmg" and "크리티컬 피해량" in text:
            e["crit"] = True  # 치명타일 때만
        if "마지막 코인" in text:
            e["last"] = True  # 마지막 코인에만
        if re.match(r"\s*\[크리티컬", text):  # 크리티컬 적중 시 효과는 치명타를 켰을 때만 (고점은 치명타 없음, 2026-12-10)
            e["crit"] = True
        if text.lstrip().startswith("[재사용"):
            e["reuse_only"] = True  # 재사용으로 때릴 때만
        if e["t"] == "power" and re.search(r"이 코인의 (?:최종 )?위력", text):
            e["coin_only"] = True  # 그 코인에만 (합 위력에는 안 들어감, 2026-12-15)
    cond = TAG.sub("", text[:first]).strip().rstrip(",").strip()
    if MANCH.search(text) or PAREN.search(text):
        cond = re.split(r"\(|[×xX*]", cond)[0].strip(" ,")
    return effs, cond, None


def weight_inc(s):
    """스킬 문장에서 공격 가중치 증가 최대값 합 ('가중치 +1 (최대 2)', '+1/+2', '…만큼 공격 가중치 증가 (최대 2)')"""
    tot = 0
    for f in (s.get("fx") or []) + [g for c in s.get("cf") or [] for g in c.get("fx") or []]:
        if "가중치보다" in f or "가중치 1당" in f:
            continue
        m = re.search(r"가중치\s*(?:\+\s*(\d+)(?:\s*/\s*\+\s*(\d+))?|(?:이|가|를)?\s*증가)", f)
        if not m:
            continue
        mx = MAX.search(f[m.end():m.end() + 20])
        tot += int(mx.group(1)) if mx else int(m.group(2) or m.group(1) or 0)
    return tot


ATTACK = {"참격", "관통", "타격"}


def slot_ok(sel, s):
    """패치 효과를 넣을 스킬: 'all'(E.G.O 뺀 모든 스킬) / 'attack'(공격 스킬) / ['S1', 'S3x', 'DEF2:이름 앞부분', …]"""
    if sel == "all":
        return True
    if sel == "attack":
        return s.get("type") in ATTACK
    return any(s["slot"] == k or (":" in k and k.split(":")[0] == s["slot"] and s.get("name", "").startswith(k.split(":", 1)[1])) for k in sel)  # 'DEF2:반달리즘' = 슬롯이 같은 스킬 중 이름으로


def main():
    ids = json.load(open("data/db/identities.json", encoding="utf8"))["identities"]
    # 사용자가 정한 기본값: {sinner, name, slot, text(문장 일부), on, n, note}
    ovr = json.load(open("data/calc/rule_overrides.json", encoding="utf8"))["rules"]
    patch = json.load(open("data/calc/calc_patch.json", encoding="utf8"))["ids"]
    out, fails, n_hit, n_ok = {}, collections.defaultdict(list), 0, 0
    for x in ids:
        for si, s in enumerate(x.get("skills", [])):
            rules = []
            lists = [("fx", s.get("fx") or [])] + [(c["n"], c.get("fx") or []) for c in s.get("cf") or []]
            for src, fl in lists:
                for i, f in enumerate(fl):
                    if not ANY.search(f):
                        continue
                    n_hit += 1
                    effs, cond, why = parse(f)
                    if why:
                        key = ("(제외) " + why) if why in ("다음 턴 효과", "받는 피해(수비 쪽)", "아군 대상 효과", "흐트러짐 피해") else why
                        fails[key].append(f"{x['sinner']} {x['name']} · {s['slot']} {s.get('name')}: {f}")
                        continue
                    n_ok += 1
                    r = {"src": src, "i": i, "text": f, "cond": cond, "eff": effs}
                    if f.lstrip().startswith("-"):  # '- …' 줄은 윗줄이 조건
                        par = next((p for p in reversed(fl[:i]) if not p.lstrip().startswith("-")), None)
                        if par:
                            r["ctx"] = par
                    if re.search(r"타겟이 아군|아군을 (?:처치|사망)", r["cond"] + " " + (r.get("ctx") or "")):
                        r["set"] = {"on": False, "n": 1}  # 아군을 때리거나 처치했을 때만 → 적 상대 고점에서는 끔
                    if "가중치보다 낮은" in f:  # 1인 기준: (공격 가중치 + 스킬의 가중치 증가 최대 − 1)번 (사용자 결정 2026-12-10)
                        r["wt"] = max(0, (s.get("w") or 1) + weight_inc(s) - 1)
                    for o in ovr:
                        if o["sinner"] == x["sinner"] and o["name"] == x["name"] and o["slot"] == s["slot"] and o["text"] in f:
                            r["set"] = {"on": o["on"], "n": o.get("n", 1)}
                    if "확률" in f or "확률" in (r.get("ctx") or ""):
                        r["prob"] = True
                    if r.get("ctx") and re.search(r"(?<!해)(당|마다)[, ]", r["ctx"]):  # '…10당,' 다음 줄 '- 마지막 코인 1회 재사용 (스킬당 최대 2회)'
                        for e in effs:
                            k = REUSE_N.search(f)
                            if e["t"] == "reuse" and k:
                                e.update(per=True, v=1, max=int(k.group(1)))
                    if "합 횟수" in r["cond"] and "set" not in r:  # 합 승리 시 합 횟수 비례 효과는 기본 꺼짐 (고점 기준 합 횟수 없음, 2026-12-11)
                        mx = max([abs(e["max"] / e["v"]) for e in effs if e.get("per") and e.get("max") and e["v"]] or [1])
                        r["set"] = {"on": False, "n": int(-(-mx // 1))}
                    if "대신" in f and "부여하지 않" not in f:  # '- …이면, 대신 피해량 +60%' → 앞 효과와 둘 중 하나 (2026-12-15)
                        ts = {e["t"] for e in effs}
                        prev = [k for k, q in enumerate(rules) if str(q["src"]) == str(src) and {e["t"] for e in q["eff"]} & ts]
                        if prev:
                            r["rep"] = prev[-2:] if "두 효과" in f else prev[-1:]
                    rules.append(r)
            # '충전 15 미만이면 10 소모해 +1' / '15 소모해 +2'처럼 둘 중 하나만 쓰는 효과 → '미만이면' 쪽은 꺼진 채 시작 (excl)
            grp = collections.defaultdict(list)
            for r in rules:
                if len(r["eff"]) == 1 and "소모" in r["cond"] and not r["text"].lstrip().startswith("-"):
                    grp[(str(r["src"]), r["eff"][0]["t"])].append(r)
            for rs in grp.values():
                if len(rs) > 1:
                    for r in rs:
                        if "미만이면" in r["cond"]:
                            r["excl"] = True
            pat = patch.get(x["sinner"] + "|" + x["name"], {})
            for p in pat.get("rules", []):  # 만든 규칙 고치기: 켜고 끄기, 횟수, 지난 턴 효과
                for r in rules:
                    if (p["slot"] == s["slot"] or (":" in p["slot"] and slot_ok([p["slot"]], s))) and p["text"] in r["text"]:  # 'S3x:라 보라시테' = 이름으로
                        if "on" in p or "n" in p:
                            r["set"] = {"on": p.get("on", r.get("set", {}).get("on", True)), "n": p.get("n", r.get("set", {}).get("n", 1))}
                        if p.get("prev"):
                            r["meta"] = dict(r.get("meta", {}), prev=1)
                        if "eff" in p:
                            r["eff"] = p["eff"]
            for p in pat.get("add", []):  # 데이터에 없는 효과·패시브 (손으로 넣음)
                if slot_ok(p.get("slot", "all"), s):
                    r = {"src": p.get("src", "fx"), "i": -1, "text": p["label"], "cond": "", "eff": [dict({"per": False, "max": None}, **e) for e in p["eff"]]}
                    r["set"] = {"on": p.get("on", True), "n": p.get("n", 1)}  # 손으로 넣은 효과는 −값(적 레벨 감소 등)도 켜진 채 시작
                    r["meta"] = {"lab": p["label"], "kind": p.get("kind", "passive")}
                    if p.get("prev"):
                        r["meta"]["prev"] = 1
                    if p.get("tg"):
                        r["meta"]["tg"] = p["tg"]  # 대상 수가 이만큼 이상일 때만
                    rules.append(r)
            if rules:
                out.setdefault(x["id"], {})[str(si)] = rules
    ids_out = {}
    for x in ids:  # 인격별 설정: 치명타 기본값, 반격 공격 종류, 스킬 값 바꾸기
        pat = patch.get(x["sinner"] + "|" + x["name"], {})
        o = {k: pat[k] for k in ("crit", "counter", "skills", "note") if k in pat}
        if o:
            ids_out[x["id"]] = o
    miss = [k for k in patch if not any(x["sinner"] + "|" + x["name"] == k for x in ids)]
    if miss:
        print("패치에 있는데 인격이 없음:", miss)
    json.dump({"about": "딜 계산기용 스킬 조건 효과. tools/skill_calc.py가 만든다. 키: 인격 id → 스킬 순서(skills 배열 번호)", "rules": out, "ids": ids_out},
              open("data/calc/skill_rules.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
    with open("data/calc/skill_rules_fail.md", "w", encoding="utf8") as fp:
        fp.write(f"# 스킬 조건 효과 추출 결과\n\n위력·피해 관련 문장 {n_hit}개 중 계산에 넣음 {n_ok}개.\n\n")
        for why, ls in sorted(fails.items(), key=lambda kv: (kv[0].startswith("(제외)"), -len(kv[1]))):
            fp.write(f"## {why} ({len(ls)}개)\n\n" + "".join(f"- {l}\n" for l in ls) + "\n")
    print(f"관련 문장 {n_hit} · 계산에 넣음 {n_ok}")
    for why, ls in sorted(fails.items(), key=lambda kv: -len(kv[1])):
        print(f"  {why}: {len(ls)}")


if __name__ == "__main__":
    main()
