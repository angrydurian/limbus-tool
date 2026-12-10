"""올리기용 사이트 만들기: limbus-tool.html(그림을 모두 담은 한 파일) → build/
  build/index.html          그림을 뺀 사이트 (죄악·공격 유형 아이콘 17개만 남김)
  build/icons/kw-NN.js      키워드 아이콘 나눔 파일
  build/icons/gift-NN.js    기프트 아이콘 나눔 파일
claude.ai는 한 파일에 그림(data: 주소)이 수백 개면 내용을 검사하지 못해 조직 밖 사람에게 페이지가 안 열린다(2026-12-08 확인).
그래서 깃허브의 limbus-tool.html은 한 파일로 두고, 아티팩트에 올릴 때만 이 도구로 나눈다.
사용: python3 -I tools/build_site.py [파일당 그림 수, 기본 50]
올리기: Artifact publish file_path=build/index.html, files={"icons/kw-01.js":"build/icons/kw-01.js", ...} (도구가 마지막에 목록을 출력)"""
import json, os, re, shutil, sys

SRC = "limbus-tool.html"
OUT = "build"
PER = int(sys.argv[1]) if len(sys.argv) > 1 else 50


def chunks(d, n):
    items = list(d.items())
    return [dict(items[i:i + n]) for i in range(0, len(items), n)]


def js_obj(d):
    return json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


lines = open(SRC, encoding="utf8").read().split("\n")

# 1) 키워드 아이콘: 'Object.assign(ICONS,{...});' 줄을 빼서 나눔 파일로
kw = {}
keep = []
for l in lines:
    if l.startswith("Object.assign(ICONS,{") and l.endswith("});"):
        kw.update(json.loads(l[len("Object.assign(ICONS,"):-2]))
    else:
        keep.append(l)
lines = keep
ic = next(i for i, l in enumerate(lines) if l.startswith("const ICONS={"))
base_icons = lines.pop(ic)  # 죄악·공격 유형 17개: 나눔 파일보다 먼저 정의돼야 해서 앞 스크립트로 옮김
st = max(i for i in range(ic) if lines[i].strip() == "<script>")
kw_parts = chunks(kw, PER)
kw_files = [f"icons/kw-{i + 1:02d}.js" for i in range(len(kw_parts))]
lines[st:st] = ["<script>" + base_icons + "</script>"] + [f'<script src="{f}"></script>' for f in kw_files]

# 2) 기프트 아이콘: GIFT_DB.icons를 비우고 나눔 파일로
s = "\n".join(lines)
m = re.search(r"/\*GIFT_DATA_START\*/const GIFT_DB=(.*?);/\*GIFT_DATA_END\*/</script>", s, re.S)
db = json.loads(m.group(1))
gi = db["icons"]
db["icons"] = {}
gift_parts = chunks(gi, PER)
gift_files = [f"icons/gift-{i + 1:02d}.js" for i in range(len(gift_parts))]
block = "/*GIFT_DATA_START*/const GIFT_DB=" + js_obj(db) + ";/*GIFT_DATA_END*/</script>" + "".join(f'\n<script src="{f}"></script>' for f in gift_files)
s = s[:m.start()] + block + s[m.end():]

left = len(re.findall(r"data:image/", s))
assert left <= 20, f"사이트 파일에 그림이 {left}개 남음"

if os.path.isdir(OUT):
    shutil.rmtree(OUT)
os.makedirs(OUT + "/icons")
open(OUT + "/index.html", "w", encoding="utf8").write(s)
for f, part in zip(kw_files, kw_parts):
    open(f"{OUT}/{f}", "w", encoding="utf8").write("Object.assign(ICONS," + js_obj(part) + ");\n")
for f, part in zip(gift_files, gift_parts):
    open(f"{OUT}/{f}", "w", encoding="utf8").write("Object.assign(GIFT_DB.icons," + js_obj(part) + ");\n")

print(f"index.html {len(s) // 1024}KB, 남은 그림 {left}개")
print(f"키워드 아이콘 {len(kw)}개 → {len(kw_files)}개 파일, 기프트 아이콘 {len(gi)}개 → {len(gift_files)}개 파일 (파일당 최대 {PER}개)")
print("files=" + json.dumps({f: f"{OUT}/{f}" for f in kw_files + gift_files}, ensure_ascii=False))
