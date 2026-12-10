"""딜 계산기용 E.G.O 기프트 효과 추출 (2026-12-10, database 브랜치 시험판)
gifts/gifts.json의 효과 문장(기본·+·++)에서 위력·피해 효과를 뽑아 data/calc/gift_rules.json을 만든다.
사용 (저장소 맨 위에서): python3 -I tools/gift_calc.py
효과 t: dmg(피해량 %) / clash(합 위력) / power(위력, 모든 스킬) / patk(공격 스킬 위력) / pdef(수비 스킬 위력)
        coin(코인 위력) / lv(공격 레벨) / foedef(적 방어 레벨, 음수=감소) / taken(적이 받는 피해 %, 취약)
  버프로 얻는 것은 값으로 바꿈: 피해량 증가 N → 피해량 +10N%, 취약 N → +10N%, 공격 레벨 증가 N → 공격 레벨 +N
  'N당 … (최대 M)'·'+(식)% (최대 M%)'는 고점 기준으로 최대값을 넣는다. percoin: 값÷코인 수 (위력은 소수점 버림, 최소 1)
규칙 하나: {i, text, eff, f(조건: phys·sin·kw·coins·slot·have), team(편성 번호 전용), alt(바로 앞 효과를 대신함), bad(손해 효과)}"""
import json, re, collections

PHYS = "참격|관통|타격"
SINS = "분노|색욕|나태|탐식|우울|오만|질투"
KWS = "화상|출혈|진동|파열|침잠|호흡|충전"
N = r"(\d+(?:\.\d+)?)"
SKIP = [r"받는 (?:\S+ )?피해량", r"보호막에 입히는", r"흐트러짐 피해", r"E\.G\.O 스킬(?:의|을|로|이)?\s*(?:사용|피해량|위력)(?!.*제외)", r"적(?:이|은)\s[^.]*얻"]


def num(s):
    v = float(s)
    return int(v) if v == int(v) else v


def maxafter(text, pos, span=40):
    m = re.match(r"[^.]{0,%d}?최대\s*%s" % (span, N), text[pos:])
    return num(m.group(1)) if m else None


def effects(text):
    out = []  # (t, v, 시작 위치)
    def add(t, v, m, per_ok=True):
        mx = maxafter(text, m.end(), 30)
        per = re.search(r"(?<!해)(당|마다)(?![가-힣])", text[max(0, m.start() - 30):m.start()])
        if per_ok and per and mx is not None:
            v = mx if t not in ("dmg", "taken") or "%" in text[m.end():m.end() + 40] else mx * 10
        out.append((t, v, m.start()))
    for m in re.finditer(r"피해량\s*\+\s*\(([^()]*(?:\([^()]*\))?[^()]*)\)\s*%", text):  # '+(10+신속×3)% (최대 25%)'
        mx = maxafter(text, m.end())
        if mx is not None:
            out.append(("dmg", mx, m.start()))
    for m in re.finditer(r"피해량\s*\+\s*" + N + r"\s*%", text):
        add("dmg", num(m.group(1)), m)
    for m in re.finditer(r"피해량(?:이|가)?\s*" + N + r"\s*%\s*증가", text):
        add("dmg", num(m.group(1)), m)
    for m in re.finditer(r"합 위력\s*([+-])\s*" + N, text):
        add("clash", num(m.group(2)) * (1 if m.group(1) == "+" else -1), m)
    for m in re.finditer(r"(최종|기본|코인|스킬|공격 스킬|수비 스킬)(?:의)?\s*위력\s*([+-])\s*" + N, text):
        t = {"코인": "coin", "공격 스킬": "patk", "수비 스킬": "pdef"}.get(m.group(1), "power")
        add(t, num(m.group(3)) * (1 if m.group(2) == "+" else -1), m)
    for m in re.finditer(r"공격 레벨\s*\+\s*" + N, text):
        add("lv", num(m.group(1)), m)
    for m in re.finditer(r"공격 레벨\s*\+\s*\([^()]*\)", text):
        mx = maxafter(text, m.end())
        if mx is not None:
            out.append(("lv", mx, m.start()))
    # '(…)만큼 공격 레벨이 증가 (최대 3)', '공격 레벨이 1씩 증가 (최대 6)', '합 위력 (속도 / 3)만큼 추가 (최대 3)' — 최대값 기준
    for m in re.finditer(r"공격 레벨(?:이|을|를)?\s*(?:" + N + r"\s*)?(?:씩|만큼)?\s*(?:추가로\s*)?증가(?!\s*\d)(?:를|을)?", text):
        mx = maxafter(text, m.end(), 25)
        v = mx if mx is not None else (num(m.group(1)) if m.group(1) else None)
        if v is not None:
            out.append(("lv", v, m.start()))
    for m in re.finditer(r"합 위력(?:이|을|를)?\s*(?:\([^)]*\)\s*만큼\s*)?(?:증가|추가)(?!\s*\d)", text):
        mx = maxafter(text, m.end(), 25)
        if mx is not None:
            out.append(("clash", mx, m.start()))
    for m in re.finditer(r"피해량 증가(?:를|을)?\s*(?:\([^)]*\)\s*만큼\s*)?얻", text):
        mx = maxafter(text, m.end(), 25)
        if mx is not None:
            out.append(("dmg", min(mx, 10) * 10, m.start()))
    for m in re.finditer(r"피해량 증가\s*\+\s*" + N + r"\s*%", text):
        mx = maxafter(text, m.end(), 25)
        out.append(("dmg", mx if mx is not None else num(m.group(1)), m.start()))
    # 코인 수에 따라: '피해량 +(20/코인 수)%', '기본 위력 +(4/코인 수) (최소 1, 소수점 버림)'
    for m in re.finditer(r"피해량\s*\+\s*\(\s*(\d+)\s*/\s*(?:남은\s*)?코인 수\s*\)\s*%", text):
        out.append(("dmg", {"percoin": int(m.group(1))}, m.start()))
    for m in re.finditer(r"기본 위력\s*\+\s*\(\s*(\d+)\s*/\s*코인 수\s*\)", text):
        out.append(("power", {"percoin": int(m.group(1))}, m.start()))
    # 버프로 얻는 것
    for m in re.finditer(r"(?<![가-힣])피해량 증가\s*" + N, text):
        out.append(("dmg", min(num(m.group(1)) if maxafter(text, m.end(), 12) is None else maxafter(text, m.end(), 12), 10) * 10, m.start()))
    for m in re.finditer(r"공격 레벨 증가\s*" + N, text):
        mx = maxafter(text, m.end(), 12)
        out.append(("lv", mx if mx is not None else num(m.group(1)), m.start()))
    for m in re.finditer(r"공격 위력 증가\s*" + N, text):
        out.append(("patk", num(m.group(1)), m.start()))
    for m in re.finditer(r"합 위력 증가\s*" + N, text):
        out.append(("clash", num(m.group(1)), m.start()))
    for m in re.finditer(r"(?:^|[\s,])위력 증가\s*" + N, text):
        prev = text[:m.start()].split()[-1:] or [""]
        if not re.search(KWS + "|공격|수비|합", prev[0]):
            out.append(("power", num(m.group(1)), m.start()))
    for m in re.finditer(r"방어 레벨 감소\s*" + N, text):
        out.append(("foedef", -num(m.group(1)), m.start()))
    for m in re.finditer(r"방어 레벨이[^.]{0,30}?만큼 감소", text):  # '2만큼 감소' / '(3 + 파열 위력/2) 만큼 감소. (최대 6)'
        k = re.search(N + r"\s*만큼 감소$", m.group(0))
        mx = maxafter(text, m.end(), 25)
        v = mx if mx is not None else (num(k.group(1)) if k else None)
        if v is not None:
            out.append(("foedef", -v, m.start()))
    for m in re.finditer(r"피해량이\s*" + N + r"\s*%씩 증가", text):
        mx = maxafter(text, m.end(), 25)
        out.append(("dmg", mx if mx is not None else num(m.group(1)), m.start()))
    for m in re.finditer(r"합 위력 증가(?:를|을)\s*[^.]{0,50}?만큼 얻", text):
        mx = maxafter(text, m.end(), 25)
        if mx is not None:
            out.append(("clash", mx, m.start()))
    for m in re.finditer(r"(코인|최종) 위력\s*\+\s*\(\s*(\d+)\s*/\s*코인 수\s*\)\s*(\((?:더하기|빼기) 코인 적용\))?", text):  # 남겨진 신탁류
        out.append(("coin" if m.group(1) == "코인" else "power", {"percoin": int(m.group(2)), "sign": ("+" if "더하기" in (m.group(3) or "") else "-" if m.group(3) else None)}, m.start()))
    for m in re.finditer(r"(?<![가-힣])취약\s*" + N + r"[^.]{0,6}부여", text):
        out.append(("taken", min(num(m.group(1)), 10) * 10, m.start()))
    return out


def filters(text, first):
    f = {}
    head = text  # 조건은 문장 전체에서 (효과 대상 앞뒤로 다 나옴)
    ph = re.findall(r"(" + PHYS + r")\s*(?:기본\s*)?(?:공격\s*)?(?:스킬|피해)", head)
    if ph:
        f["phys"] = sorted(set(ph))
    sn = [(m.group(1), "보유" in text[m.end():m.end() + 8]) for m in re.finditer(r"(" + SINS + r")\s*속성(?:의)?\s*(?:공격\s*)?스킬", head)]
    if sn:
        f["sin"] = sorted({s for s, _ in sn})
        if all(h for _, h in sn):
            f["have"] = True  # 그 속성 스킬을 '보유한' 인격이면
    kws = [(m.group(1), "보유" in text[m.end():m.end() + 8]) for m in re.finditer(r"(" + KWS + r")[^.]{0,40}?부여하는\s*(?:기본\s*)?(?:공격\s*)?스킬", head)]
    if kws:
        f["kw"] = sorted({k for k, _ in kws})
        if all(h for _, h in kws):
            f["kwhave"] = True  # 그 키워드를 주는 스킬을 '보유한' 인격이면
    if re.search(r"빼기 코인 스킬(?:\(E\.G\.O 스킬 제외\))?(?:을|를)?\s*(?:사용|일 경우)", text) and "코인 수" not in text:
        f["minus"] = True
    m = re.search(r"코인 수가\s*(\d+)\s*개 이하", text)
    if m:
        f["coins"] = int(m.group(1))
    if "단일 코인" in text:
        f["coins"] = 1
    m = re.search(r"스킬\s*([123])\s*(?:의\s*)?(?:피해량|위력|합 위력|공격 레벨)", text)
    if m:
        f["slot"] = "S" + m.group(1)
    if "수비 스킬" in text and "수비 스킬 위력" not in text and not re.search(r"수비 스킬(?:을)?\s*(?:사용|장착)", text):
        f["def"] = True
    return f


def parse_list(lines):
    rules, team, fails = [], None, []
    for i, line in enumerate(lines):
        mt = re.search(r"\[편성\s*(\d+)\s*번", line)
        if mt:
            team = int(mt.group(1))
            if len(line.strip()) < 20:
                continue
        if any(re.search(p, line) for p in SKIP):
            continue
        effs = effects(line)
        if not effs:
            if re.search(r"피해량|합 위력|공격 레벨|위력 [+-]", line):
                fails.append(line)
            continue
        # 같은 자리에서 두 번 잡힌 것 빼기
        seen, eff = set(), []
        for t, v, at in sorted(effs, key=lambda e: e[2]):
            if (t, at) in seen:
                continue
            seen.add((t, at))
            if isinstance(v, dict):
                e = {"t": t, "v": v["percoin"], "percoin": True}
                if v.get("sign"):
                    e["sign"] = v["sign"]  # 더하기/빼기 코인 스킬에만
                elif "빼기 코인 스킬일 경우" in line:
                    e["sign"] = "-"
                eff.append(e)
            else:
                eff.append({"t": t, "v": v})
        r = {"i": i, "text": line, "eff": eff, "f": filters(line, min(e[2] for e in effs))}
        if team:
            r["team"] = team
        if re.search(r"효과가 (?:강화|변경)되어|대신", line) and rules:
            r["alt"] = True
        if any(e["v"] < 0 and e["t"] != "foedef" for e in eff):
            r["bad"] = True
        if line.lstrip().startswith("-"):
            par = next((p for p in reversed(lines[:i]) if not p.lstrip().startswith("-") and not p.startswith("[편성")), None)
            if par:
                r["ctx"] = par
        rules.append(r)
    return rules, fails


def main():
    L = json.load(open("gifts/gifts.json", encoding="utf8"))
    L = L if isinstance(L, list) else (L.get("gifts") or list(L.values())[0])
    out, fails, cnt = {}, [], collections.Counter()
    for g in L:
        e, item = g.get("effects") or {}, {}
        for lvl in ("base", "plus", "plus2"):
            if e.get(lvl):
                rs, fl = parse_list(e[lvl])
                if rs:
                    item[lvl] = rs
                if lvl == "base":
                    fails += [f"{g['name']}: {x}" for x in fl]
        if item:
            out[g["name"]] = item
            cnt[g.get("tier")] += 1
    json.dump({"about": "딜 계산기용 E.G.O 기프트 효과. tools/gift_calc.py가 만든다. 키: 기프트 이름 → 강화 단계(base/plus/plus2)", "rules": out},
              open("data/calc/gift_rules.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
    with open("data/calc/gift_rules_fail.md", "w", encoding="utf8") as fp:
        fp.write(f"# 기프트 효과 추출 결과\n\n계산할 효과가 있는 기프트 {len(out)}개 / 전체 {len(L)}개.\n\n## 위력·피해 단어가 있는데 못 읽은 문장 ({len(fails)}개)\n\n" + "".join(f"- {x}\n" for x in fails))
    print(f"계산 기프트 {len(out)} / {len(L)} · 등급별 {dict(cnt)} · 못 읽음 {len(fails)}")


if __name__ == "__main__":
    main()
