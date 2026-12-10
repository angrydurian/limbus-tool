"""딜 계산기용 인격 스킬 조건 효과 추출 (2026-12-10, database 브랜치 시험판)
data/db/identities.json의 스킬 fx·cf 문장에서 위력·피해 효과를 뽑아 data/calc/skill_rules.json을 만든다.
사용 (저장소 맨 위에서): python3 -I tools/skill_calc.py   → 결과 개수와 실패 목록(data/calc/skill_rules_fail.md)
효과 t: power(최종·기본·스킬 위력) / coin(코인 위력) / clash(합 위력) / dmg(피해량 %) / lv(공격 레벨)
  v: 1회 값(부호 포함), per: 'N당' 비례형, max: (최대 M) — 고점은 비례형이면 max까지 적용
규칙 하나: {src:'fx'|코인번호, i:문장 순서, text, cond(조건 글), eff:[{t,v,per,max}]}"""
import json, re, collections

TGT = {"최종 위력": "power", "기본 위력": "power", "스킬 위력": "power", "코인 위력": "coin", "합 위력": "clash", "피해량": "dmg", "공격 레벨": "lv"}
EFF = re.compile(r"(최종 위력|기본 위력|스킬 위력|코인 위력|합 위력|피해량|공격 레벨)\s*([+-])\s*(\d+(?:\.\d+)?)\s*(%?)")
FORMULA = re.compile(r"(최종 위력|기본 위력|스킬 위력|코인 위력|합 위력|피해량|공격 레벨)\s*([+-])\s*\(")
EFF2 = re.compile(r"(최종 위력|기본 위력|스킬 위력|코인 위력|합 위력|피해량|공격 레벨)(?:이|가)?\s*(\d+(?:\.\d+)?)\s*(%?)\s*(증가|감소)")  # '피해량이 6% 증가'
ANY = re.compile(r"(최종 위력|기본 위력|스킬 위력|코인 위력|합 위력|피해량|공격 레벨)(\s*[+-]|(?:이|가)?\s*\d+(?:\.\d+)?\s*%?\s*(증가|감소))")
MAX = re.compile(r"최대\s*(\d+(?:\.\d+)?)\s*%?")
TAG = re.compile(r"^\s*(\[[^\]]*\]\s*)+")
# 계산과 상관없는 문장: 다음 턴·아군·받는 피해·부여/얻음(버프 주기)
SKIP = [(re.compile(r"다음 턴"), "다음 턴 효과"), (re.compile(r"받는 피해량"), "받는 피해(수비 쪽)"),
        (re.compile(r"아군(?:의|에게|이|은|들)"), "아군 대상 효과")]


def parse(text):
    """문장 → (eff 목록, 조건, 실패 이유)"""
    for p, why in SKIP:
        if p.search(text):
            return None, None, why
    effs = []
    ms = [(m, m.groups()) for m in EFF.finditer(text)] + [(m, (m.group(1), "+" if m.group(4) == "증가" else "-", m.group(2), m.group(3))) for m in EFF2.finditer(text)]
    for m, (name, sign, num, pct) in sorted(ms, key=lambda q: q[0].start()):
        t = TGT[name]
        if t == "dmg" and not pct:
            return None, None, "피해량 숫자에 %가 없음"
        v = float(num) * (1 if sign == "+" else -1)
        if v == int(v):
            v = int(v)
        head = text[:m.start()]
        per = bool(re.search(r"(?<!해)(당|마다)(?![가-힣])", head[-40:]))  # '4당', '1% 당', '화상당', '5마다' ('해당'은 아님)
        mx = MAX.search(text[m.end():m.end() + 25])
        effs.append({"t": t, "v": v, "per": per, "max": (float(mx.group(1)) if mx else None), "_at": m.start()})
    for m in FORMULA.finditer(text):  # '피해량 +(…)% (최대 30%)' 처럼 식으로 된 것: 최대값이 있으면 그 값으로
        name, sign = m.groups()
        close = text.find(")", m.end())
        mx = MAX.search(text[close:close + 25]) if close > 0 else None
        t = TGT[name]
        inner = text[m.end():close] if close > 0 else ""
        k = re.search(r"[×x*]\s*(\d+(?:\.\d+)?)\s*$", inner)  # '(소모한 탄환 × 10)' → 1당 10
        if not mx and not k:
            return None, None, "식으로 된 값인데 최대값이 없음"
        v = float(k.group(1)) if k else 1
        v = int(v) if v == int(v) else v
        effs.append({"t": t, "v": v * (1 if sign == "+" else -1), "per": True, "max": (float(mx.group(1)) if mx else None), "formula": True,
                     "unit": re.sub(r"\s*[×x*]\s*\d+(?:\.\d+)?\s*$", "", inner).strip() if k else None})
    if not effs:
        return None, None, "모양을 못 읽음"
    # '코인 위력 +1 (속도 차이 2당 코인 위력 +1, 최대 2)'처럼 괄호 안이 앞 효과의 자세한 설명이면 앞 것을 뺌
    drop = set()
    for a in range(len(effs)):
        for b in range(a + 1, len(effs)):
            ea, eb = effs[a], effs[b]
            if ea["t"] == eb["t"] and "_at" in ea and "_at" in eb:
                seg = text[ea["_at"]:eb["_at"]]
                if "(" in seg and ")" not in seg:
                    drop.add(a)
    effs = [e for k, e in enumerate(effs) if k not in drop]
    for e in effs:
        e.pop("_at", None)
    for e in effs:
        if e["t"] == "dmg" and "크리티컬 피해량" in text:
            e["crit"] = True  # 치명타일 때만
        if "마지막 코인" in text:
            e["last"] = True  # 마지막 코인에만
        if e["max"] is not None and e["max"] == int(e["max"]):
            e["max"] = int(e["max"])
    first = min([m.start() for m in ANY.finditer(text)])
    cond = TAG.sub("", text[:first]).strip().rstrip(",").strip()
    cond = re.sub(r"(이면|일 때|면)\s*$", r"\1", cond)
    return effs, cond, None


def main():
    ids = json.load(open("data/db/identities.json", encoding="utf8"))["identities"]
    out, fails, n_hit, n_ok = {}, collections.defaultdict(list), 0, 0
    for x in ids:
        for si, s in enumerate(x.get("skills", [])):
            rules = []
            srcs = [("fx", i, f) for i, f in enumerate(s.get("fx") or [])]
            for c in s.get("cf") or []:
                srcs += [(c["n"], i, f) for i, f in enumerate(c.get("fx") or [])]
            for src, i, f in srcs:
                if not ANY.search(f):
                    continue
                n_hit += 1
                effs, cond, why = parse(f)
                if why:
                    if why not in ("다음 턴 효과", "받는 피해(수비 쪽)", "아군 대상 효과"):
                        fails[why].append(f"{x['sinner']} {x['name']} · {s['slot']} {s.get('name')}: {f}")
                    else:
                        fails["(제외) " + why].append(f"{x['sinner']} {x['name']} · {s['slot']}: {f}")
                    continue
                n_ok += 1
                rules.append({"src": src, "i": i, "text": f, "cond": cond, "eff": effs})
            if rules:
                out.setdefault(x["id"], {})[str(si)] = rules
    json.dump({"about": "딜 계산기용 스킬 조건 효과. tools/skill_calc.py가 만든다. 키: 인격 id → 스킬 순서(skills 배열 번호)", "rules": out},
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
