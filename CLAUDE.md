# 림버스 컴퍼니 편성 도구 — Claude 작업 규칙

자세한 내용은 `docs/HANDOFF.md`를 먼저 읽는다. 아래는 매번 지킬 핵심만 모은 것이다.

## 프로젝트
- 본 프로그램은 단일 파일 `limbus-tool.html` (현재 v0.10). 2026-11-02 GitHub로 옮기면서 버전 번호를 v0.1부터 새로 시작했다(v0.1 = 이전 번호 v3.0). 문서에 나오는 v1.x~v3.0은 이전 번호다.
- **버전을 올릴 때 순서 (2026-12-08)**: main에서 `python3 -I tools/release_notes.py v0.N` (홈 '업데이트 소식' 카드: 지난 버전과 데이터 비교 + 새 이벤트) → main 커밋·푸시 → 버전 브랜치에 main 받아 와 `embed_db.py`(필요하면 `embed_gifts.py`) → `build_site.py` → 테스트 → 올리기.
- **인격·E.G.O만 넣을 때는 버전을 올리지 않는다 (2026-12-09 사용자 결정)**: main에 데이터를 넣고 `python3 -I tools/release_notes.py --info` → 홈 '업데이트 소식'에 버전 대신 '신규 인격 정보 · 날짜' 카드가 생긴다. 이어서 main에서 `embed_db.py` → `build_site.py` → 테스트 → 같은 링크에 올리기 → main 커밋(`신규 인격 정보: ...`). 버전 브랜치·PR은 쓰지 않는다(버전 브랜치는 나중에 main을 받아 오면 됨). 사이트 표시 v0.N은 그대로. 이 카드를 보여 주는 코드는 v0.10 PR(#9)로 main에 들어가 있다(2026-12-10 합침, 첫 '신규 인격 정보' 올림).
- **올릴 때는 `python3 -I tools/build_site.py`로 `build/`를 만들어 올린다 (2026-12-08)**: `file_path=build/index.html`, `files`에 도구가 출력한 `icons/*.js` 목록. 한 파일에 그림이 수백 개면 claude.ai가 검사를 못 해 조직 밖 사람에게 안 열리기 때문. 깃허브의 `limbus-tool.html`은 그림을 다 담은 한 파일로 둔다(`build/`는 올리지 않음). 올린 결과에 그림 관련 경고가 나오면 파일당 개수를 줄여(`build_site.py 30`) 다시 올린다.
- 사이트는 claude.ai 아티팩트 공개 링크 `https://claude.ai/artifact/N4Ndtt57YxjetpMU7aSUJD` 하나로 운영한다. 새 링크를 만들지 않는다(데이터 저장소가 링크별로 따로 생김).
- 런타임 기능(capabilities)은 그대로 유지한다:
  `{"db":{"rules":[{"path":"identities","read":"view","write":"admin"},{"path":"egos","read":"view","write":"admin"},{"path":"drafts","read":"admin","write":"admin"},{"path":"history","read":"admin","write":"admin"},{"path":"recs","read":"view","write":"admin"}]},"sample":{},"user":{}}`

- **디자인 시험용 링크 (2026-11-26 사용자 요청, 예외)**: `https://claude.ai/artifact/2ZoMjsnxDiYJn7MAMW7D8Z` — 본 링크를 대신하지 않는 미리 보기 전용. 저장 공간 기능 없이 올림(데이터는 사이트 안에 있음). 큰 화면 변경은 여기서 먼저 확인받고 본 링크에 반영한다.

## 작업 순서
1. 요구사항을 정리해서 보여주고, 사용자가 명시적으로 승인한 뒤에 코드를 고친다.
2. 고친 뒤 headless 브라우저(playwright)로 테스트한다. 실패하면 올리지 않고 보고한다.
3. 통과하면 같은 공개 링크를 업데이트하고, 커밋을 남긴 뒤 사용자에게 알린다. 버전 커밋은 메시지 첫 줄을 `v0.9: ...`처럼 버전으로 시작한다. 태그(`v0.9`)도 달아서 푸시하되, 클라우드 세션에서 태그 푸시가 막히면(2026-11-02 확인) 커밋 메시지 표기만으로 둔다.
   - **main에 올렸을 때 알림 (2026-12-15 사용자 요청)**: main에 커밋·합치기를 해서 외부 GitHub 주소에도 바뀌는 내용이 생기면, 알릴 때 claude.ai 링크와 함께 외부 주소 https://angrydurian.github.io/limbus-tool/limbus-tool.html 도 보낸다(반영까지 1~2분 걸린다고 덧붙임).
4. 화면·데이터 구조를 바꾸면 `docs/HANDOFF.md`(결정 기록)와 `docs/EGO-변환-안내.md`도 함께 고친다.

## 깃허브 올리는 법 (2026-11-14 요청, 2026-11-21 두 갈래로 바꿈)
- **데이터는 main에 바로**: `gifts/`, `keywords/`, `data/`(인격·E.G.O·추천 덱 `data/db/` 포함) 아래 파일(데이터 json, 아이콘, 생성된 md, 데이터 넣는 도구 `parse_gifts.py`·`add_icon.py`·`make_md.py`)은 새로 넣든 고치든 main에 바로 커밋·푸시한다. PR을 만들지 않는다.
  - json을 고치면 `gifts.md` 같은 생성 파일도 같이 다시 만들어 올린다. 사용자가 깃허브 웹에서 json을 직접 고쳤다고 하면 md만 다시 만든다.
- **사이트·문서는 PR로**: `limbus-tool.html`, `docs/`, `CLAUDE.md`, `README.md`는 다음 작업 브랜치(지금은 `v0.17`)에 커밋하고 그 브랜치의 PR 하나에 모은다.
  - 버전을 올릴 때(테스트 통과 → 공개 링크 업데이트) 그 PR을 main에 합친다. 버전 브랜치는 데이터 작업 뒤 main을 받아 와(merge) 최신 데이터를 사이트에 넣는다.
  - 다음 수정부터는 새 버전 브랜치(`v0.17`)와 새 PR을 만든다. PR 설명에는 들어간 수정 목록을 계속 갱신한다.
  - 합친(PR이 main에 들어간) 브랜치는 다시 쓰지 않고 다음 번호로 새로 만든다. 버전 표시를 안 올리고 합쳤어도 마찬가지다(2026-12-10: `v0.10`은 버전 v0.9 그대로 합쳤고, 다음은 `v0.11`). 브랜치 번호와 사이트 버전 표시는 달라도 된다.
- 사이트는 데이터를 파일 안에 넣어 쓰므로, main의 데이터를 고쳐도 공개 사이트에는 다음 버전 때 반영된다.
- **v0.5부터 인격·E.G.O·추천 덱의 원본은 깃허브 `data/db/`**(identities.json, egos.json, recs.json)이다. 사이트는 이 데이터를 파일 안에 넣어 쓴다(`python3 -I tools/embed_db.py`, 기프트는 `tools/embed_gifts.py`). 시너지는 `data/db/synergies.json`. 키워드 설명(`keywords/keywords.json`)은 `python3 -I tools/embed_keywords.py`로 넣는다.
  - 딜 계산기(v0.10): 인격을 넣거나 `data/calc/calc_patch.json`을 고치면 `python3 -I tools/skill_calc.py` → `embed_calc.py` → `build_site.py` 순서로 다시 만든다. 자세한 건 `docs/HANDOFF.md` 'v0.10 딜 계산기'. 저장 공간(db)의 identities/egos/recs는 더 읽지 않는다.
  - 사이트 관리자 탭에서 저장하면 그 기기에만 먼저 적용되고 '깃허브 반영 대기'에 모인다. 사용자가 '변경분 복사' JSON을 채팅에 주면 `python3 -I tools/apply_pending.py 파일`로 `data/db/`에 반영해 main에 올리고, 다음 버전 때 사이트에 넣는다.
  - 캡처로 받은 인격·E.G.O JSON도 같은 형식으로 `data/db/`에 넣을 수 있다.
- **입력 도구 (2026-11-27, 이벤트 양식 2026-12-08)**: 사용자가 깃허브 이슈 양식(기프트 / 인격·E.G.O / 신규 이벤트)으로 직접 넣으면 자동 처리가 main에 커밋한다. 자세한 건 `docs/입력-도구.md`. 캡처를 JSON으로 바꿔 줄 때는 "이슈 양식 'JSON' 칸에 붙여 넣으면 된다"고 안내한다. 대화 시작 때 '확인 필요' 라벨이 붙은 열린 이슈가 있는지도 본다.
- 개인 데이터(편성·보유), 변환 초안(drafts), 변경 기록(history)은 계속 저장 공간(db)에 있다.
- 기획서(계획)는 `docs/기획서.md`를 고친다. claude.ai 기획서 문서는 2026-11-14 이후 고치지 않는다.

## 이어서 할 일
- 대화를 시작하면 `gifts/pending/README.md`가 있는지 보고, 있으면 그 내용을 사용자에게 먼저 알린다.

## 캡처 → JSON 변환
- 인격: `docs/HANDOFF.md` 10장. E.G.O: `docs/EGO-변환-안내.md`.
- 출력 전에 JSON 문법(괄호)을 반드시 검사한다.
- 숫자가 정말 애매할 때만 `uncertain`에 넣는다. 줄바꿈처럼 보이는 문장은 한 줄로 합친다. 이탤릭 설명 문구는 뺀다.
- 특정 인격 편성 시에만 적용되는 E.G.O 패시브 효과는 `passive.extra`로 분리한다.

## 사용자와 대화
- 한국어로, 쉬운 말로 짧게.
- 수정 사항은 모아서 한 번에 반영하는 걸 선호한다.
