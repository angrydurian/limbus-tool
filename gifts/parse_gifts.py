"""나무위키 기프트 상자를 글자로 복사한 텍스트 → gifts.json에 추가/갱신.
사용: python3 gifts/parse_gifts.py 붙여넣은.txt   (상자 여러 개를 이어 붙여도 됨)"""
import json,re,sys
TIERS={"1":"Ⅰ","2":"Ⅱ","3":"Ⅲ","4":"Ⅳ","5":"Ⅴ","EX":"EX","Ⅰ":"Ⅰ","Ⅱ":"Ⅱ","Ⅲ":"Ⅲ","Ⅳ":"Ⅳ","Ⅴ":"Ⅴ"}
KWS=["화상","출혈","진동","파열","침잠","호흡","충전","참격","관통","타격"]
LABELS={"연관","등급","첫 등장","강화 여부","효과","기본 효과","+","++","언어별 표기","기프트 상세 정보"}
def parse(text):
    lines=[re.sub(r"\[([^\]]+)\]\((?:https?://)[^)]*\)",r"\1",l) for l in text.splitlines()]  # 마크다운 링크 [이름](주소) → 이름
    lines=[re.sub(r"\[\d+\]","",l).strip() for l in lines]  # 나무위키 각주 번호 제거
    lines=[l for l in lines if l]
    out=[];cur=None;sec=None
    def new(): return {"name":None,"tier":None,"keyword":None,"price":None,"source":"통상","limit":None,"related":None,"first":None,"upgrade":None,"effects":{"base":[],"plus":[],"plus2":[]}}
    i=0
    while i<len(lines):
        l=lines[i]
        m=re.match(r'^(Ⅰ|Ⅱ|Ⅲ|Ⅳ|Ⅴ|EX)\s+(.+)$',l)
        if m:
            if cur:out.append(cur)
            cur=new();cur["tier"]=m.group(1);cur["name"]=m.group(2).strip();sec=None;i+=1;continue
        if cur is None:i+=1;continue
        if l.startswith("림버스UI"):i+=1;continue
        m=re.match(r'^림버스\s*컴퍼니\s+(\S+)\s+(.+)$',l) if sec is None else None  # '림버스 컴퍼니'처럼 띄어 쓴 경우도
        if m:
            if m.group(1)=="코스트":
                cur["price"]=int(re.sub(r'\D','',m.group(2).split("[")[0]) or 0)
                if "구매불가" in m.group(2):cur["buyable"]=False
                nt=[x for x in re.findall(r"\[([^\]]+)\]",m.group(2)) if x not in("구매불가","EX")]
                if nt:cur["price_note"]=", ".join(nt)  # 예: [선택지전용]
            elif m.group(2) in KWS:cur["keyword"]=m.group(2)
            i+=1;continue
        if sec is None and len(l)<60 and "전용" in l and not l.startswith("["):  # 예: "○○ 팩 전용", "A 팩, B 팩 전용"
            cur["pack"]=[re.sub(r"\s*전용.*$","",x).strip() for x in l.split(",") if x.strip()];i+=1;continue
        if sec is None and len(l)<160 and ("한정" in l or "합성" in l or re.search(r"(저주|축복) 기프트",l)):
            parts=[x.strip() for x in re.findall(r"(?:['‘\"“][^'’\"”]*['’\"”]|[^,'‘\"“])+",l) if x.strip()]  # 따옴표 안의 쉼표('현혹, 방황, 불신')는 나누지 않음
            for x in parts:
                m2=re.match(r"^(저주|축복) 기프트$",x)
                if m2:cur["curse"]={"type":m2.group(1)}
            parts=[x for x in parts if not re.match(r"^(저주|축복) 기프트$",x)]
            Q="['‘\"“]";QE="['’\"”]"  # "'A' 한정", "'A', 'B' 한정", "'A' 한정, 'B' 한정" → 팩 여러 개
            for x in parts:
                if re.fullmatch(rf"({Q}.+?{QE}\s*(?:[&,]|및)?\s*)+(한정)?",x):
                    for nm in re.findall(rf"{Q}(.+?){QE}",x):
                        if nm not in cur.setdefault("pack",[]):cur["pack"].append(nm)
            parts=[x for x in parts if not re.fullmatch(rf"({Q}.+?{QE}\s*(?:[&,]|및)?\s*)+(한정)?",x)]
            if not parts and cur.get("pack"):cur["source"]="한정";i+=1;continue
            if not parts:i+=1;continue
            cur["source"]="합성" if any("합성" in x for x in parts) else "한정"
            lim=[(x if "한정" in x else x+" 한정") for x in parts if "한정" in x or "난이도" in x]  # "하드 난이도, '팩' 한정" → 하드 난이도 한정
            cur["limit"]=", ".join(lim) or None;i+=1;continue
        m=re.match(r"^조합식(?:\[([^\]]+)\])?$",l)
        if m:  # 괄호 안 하위 재료는 뺌. "조합식[특별]"처럼 붙은 표시는 recipe_note로
            cur["recipe"]=[x.strip() for x in re.sub(r"\s+\([^)]*\)|\([^)]*\+[^)]*\)","",lines[i+1]).split("+")]
            if cur["source"]=="통상":cur["source"]="합성"
            if m.group(1):cur["recipe_note"]=m.group(1)
            i+=2;continue
        if l=="연관":  # 연관이 여러 줄이면 ", "로 이음 (예: 집단: 피쿼드호 / 캐릭터: 창백한 고래)
            j=i+1;rel=[]
            while j<len(lines) and lines[j] not in LABELS and not lines[j].startswith("조합식"):rel.append(lines[j]);j+=1
            cur["related"]=", ".join(rel);i=j;continue
        if l=="등급":cur["tier"]=cur["tier"] or TIERS.get(lines[i+1]);i+=2;continue
        if l=="첫 등장":cur["first"]=lines[i+1];i+=2;continue
        if l=="강화 여부":cur["upgrade"]=lines[i+1]=="가능";i+=2;continue
        if l=="효과":sec="base";i+=1;continue
        if l=="기본 효과":sec="base";i+=1;continue
        if l=="+":sec="plus";i+=1;continue
        if l=="++":sec="plus2";i+=1;continue
        if l=="언어별 표기":sec="lang";i+=1;continue
        if l=="기프트 상세 정보":i+=1;continue
        if sec in("base","plus","plus2"):
            if l.startswith("(") and cur["effects"][sec]:cur["effects"][sec][-1]+=" "+l
            else:cur["effects"][sec].append(l)
        i+=1
    if cur:out.append(cur)
    for g in out:  # 저주 기프트: "…시 해당 E.G.O 기프트가 변경됨" 줄을 축복으로 바뀌는 조건으로
        c=g.get("curse")
        if c and c["type"]=="저주":
            for e in g["effects"]["base"]:
                if "기프트가 변경" in e:c["condition"]=re.sub(r"\s*해당 E\.G\.O 기프트가 변경됨\.?(\s*\([^)]*\))?$","",e).strip()
    for g in out:  # 히든 보스 기프트: 시즌이 지나면 공통 코인 위력 줄만 빠진 약화 버전이 됨
        if "히든" in (g.get("price_note") or ""):
            g["hidden"]={"weakened":[e for e in g["effects"]["base"] if not re.search(r"코인 위력 \+\(8\s*/\s*코인 수\)",e)]}
    for g in out:  # +/++ 효과가 있으면 강화 가능으로 봄(나무위키 "강화 여부" 칸 오타 대비)
        if g["effects"]["plus"] and g["upgrade"] is False:g["upgrade"]=True;g["note_fix"]="강화 여부 칸은 '불가'였지만 +/++ 효과가 있어 가능으로 저장"
    return out
if __name__=="__main__":
    p="gifts/gifts.json";d=json.load(open(p,encoding="utf8"))
    new=parse(open(sys.argv[1],encoding="utf8").read())
    by={g["name"]:g for g in d["gifts"]}
    for g in new:
        g["missing"]=[k for k in("tier","keyword","price") if g[k] is None and not(k=="keyword")]
        by[g["name"]]={**by.get(g["name"],{}),**{k:v for k,v in g.items() if v not in(None,[],{"base":[],"plus":[],"plus2":[]})}}
        by[g["name"]].setdefault("keyword",None)  # 키워드 없음(범용)도 칸은 남김
        print(g["name"],g["tier"],g["keyword"],g["price"],g["source"],g["limit"],len(g["effects"]["base"]),len(g["effects"]["plus"]),len(g["effects"]["plus2"]))
    # 저주/축복 짝 자동 연결: 짝 없는 저주·축복 중 '연관'이 같은 것이 하나씩뿐이면 묶음 (애매하면 set_pack처럼 직접 지정)
    un=lambda t:[g for g in by.values() if (g.get("curse") or {}).get("type")==t and not g["curse"].get("pair")]
    for b in un("축복"):
        cs=[c for c in un("저주") if c.get("related")==b.get("related")]
        bs=[x for x in un("축복") if x.get("related")==b.get("related")]
        if len(cs)==1 and len(bs)==1:
            cs[0]["curse"]["pair"]=b["name"];b["curse"]["pair"]=cs[0]["name"];print("짝:",cs[0]["name"],"→",b["name"])
    d["gifts"]=sorted(by.values(),key=lambda g:("Ⅰ Ⅱ Ⅲ Ⅳ Ⅴ EX".split().index(g.get("tier") or "EX"),g["name"]))
    json.dump(d,open(p,"w",encoding="utf8"),ensure_ascii=False,indent=1);print("총",len(d["gifts"]))
