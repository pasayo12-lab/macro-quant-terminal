# Macro Quant Terminal — Session Handoff (`HANDOFF.md`)

> **내일 새 대화 시작 방법:** 안티그라비티에서 `+`(새 대화) 클릭 → **`AGENTS.md`, `HANDOFF.md`, `ROADMAP.md`, `DECISION_LOG.md` 읽고 이어서 작업하자** 입력  
> *(작업 폴더 `C:\Users\park\.gemini\antigravity\scratch\macro-valley-model` 열기 권장 — `AGENTS.md`와 `.agents/skills/release-terminal/` 자동 로드)*

---

## 1. 핵심 원칙 & 협업 규칙 (가장 먼저 숙지)
- **4대 불변 원칙 (`AGENTS.md`):**
  1. **1원칙 — "그래서 수익이 되는가?" (`#71`):** 모든 기능·지표·AI 브리핑은 지금 어떤 자리인지 직관적 판단 근거에 직결.
  2. **2원칙 — "정확한가?":** 공식 거래소·공공 원천만 사용(대용 추정 금지), 사실 vs 가정 분리(`#59~66`), `SIMULATION / PAPER / LIVE` 투명 표기(`#34, #72`).
  3. **3원칙 — "속도":** 짧은 타임아웃, 다층 캐시, 원자적 파일 저장, 파이프라인 병목·잼·크래시 덤프 원천 차단.
  4. **4원칙 — "법적·보안 안전선":** 금융사 ID/PW·인증서 수집 금지 · Zero-Storage/로컬 BYOK/Stateless 프록시 · 자문/일임 문구 배제(**「날씨·자리 브리핑」 톤** + 최하단 법적 고지 푸터).
- **사용자 케어 & 파트너십 톤:**
  - 사용자는 5년간 심한 브레인포그/두통을 관리 중 → **답변은 차분하고 짧고 명확하게(인지 부하 최소화)**.
  - 스터디 자료는 **임의로 보류/폐기하지 않고** 항상 사용자 의도를 확인하며, 결정 시 제1원칙 역질문(`#59~66`)을 함께 제시.
  - 마일스톤마다 **`/compact` 타이밍 알림** + **안티그라비티 실전 활용 팁 1가지(`#42~47`)** 공유.
- **AI 키 정책:** 현재 **Gemini + 정량 엔진 자동진단 폴백** 유지. 무료 한도가 실제로 막힐 때만 사용자에게 무료 백업 키(예: Groq) 검토 요청.

---

## 2. 현재 라이브 스냅샷 (`v5.10.0`)
- **Version:** `v5.10.0` (`engine/config.py`의 `TERMINAL_VERSION` 단일 진실 소스)
- **Branch / Commit / Tag:** `main` / `v5.10.0` (4자 협의 벤치마크 Sprint 1~3 전 구간 완주: 노이즈게이트 필터·교차배지 + 장전 선행 온도계 1줄 6칩 + 차트 평단가 수평선·1줄 메모·원스크린 요약(매출·순이익 4Q/결측 숨김/테마 매칭) + 테마 히트맵 토글 + 캘린더 3열 + 장후 스캔 필터 + 맞대결 3M/6M/1Y 토글)
- **Pipeline Health:** `state/pipeline_health.json` **`18/18` 단계 `OK`** (`2026-12-31 01:15 KST`) · **AI 리그 13인 실전 반영** · **Track B 실연결 + RSS·뮤즈·제미나이 자동 수집 `ACTIVE`** · `state/market_breadth.json` WSJ 공식 NYSE 일봉 누적 중(`3/10일`) · `docs/40yr_strategy_battle.html` **21전략 · Gross vs Net 실전 마찰 감사 토글**
- **Live Vercel:** https://macro-quant-terminal.vercel.app *(HTTP 200 · 보안 헤더 적용 · 가짜 Origin `403` 차단 · Hobby `12/12` 라우트 한도 준수)*
- **GitHub Pages Mirror:** https://pasayo12-lab.github.io/macro-quant-terminal/
- **Supabase:** `macro-quant-terminal` (ref `yugmefcgtawwtgfxvmpj`, `ap-northeast-2`, owner-only RLS, `public.rls_auto_enable()` 실행 권한 회수 완료 → `SECURITY DEFINER` 경고 **0건**)
- **Installed Plugins:** `find-skills`, `github`, `supabase`, `vercel-plugin`, `lightweight-charts`, `web-design-guidelines`, `gdrive`, `gsheets`
- **Workspace Skills:** `.agents/skills/release-terminal/SKILL.md` · `.agents/skills/stock-analysis-pro/SKILL.md` *(전역 `~/.gemini/config/skills/` 동시 설치)*
- **Study Archive:** `D:\ai study\macroeconomy` (**75개 파일** — `#27` 오캡처 사진 2026-12-29 삭제 완료) · 마스터 매트릭스: `C:\Users\park\.gemini\antigravity\brain\8e6ade26-8853-4feb-a328-6a0aae9cc8ba\study_review_matrix.md`

---

## 3. 롤백 · 백업 전체 인벤토리 (3중 안전망)

### A. Git 태그 / 커밋 롤백 목록 (최근 핵심 버전)
| 태그 | 커밋 | 핵심 변경 요약 |
|---|---|---|
| **`v4.7.1`** | *(HEAD)* | 전수 감사 누락 마감: `api/stock-mentor.js` `TS모멘텀(#76)`+`AVWAP(#70)` 프롬프트·폴백 연결 + 차트 `AVWAP(20)` ±1σ 선 토글(`#btnToggleAvwap`) + `"명예의 전당"` 잔여 2곳 정리 + 구조 C 영구 삭제 + `weekly_evolution.yml` 수동 1회 실행 |
| **`v4.7.0`** | `5afab2c` | 팩 3 완료(3팩 파이프라인 완주): `#70` Rolling `AVWAP ±1σ` 바운스 4단계(`01_core_indicators.js` · `#chartSwingStrip` · AI 멘토 연동) + `engine/rd_agent_lab.py` 독립 가설 실험실(6종 가설 `CPCV 15폴드 + 마찰 검증` · 주간 워크플로 & `#byFingerCard` 연동) |
| **`v4.6.0`** | `ab1e548` | 팩 2 완료: `#76` 시계열 모멘텀(`TS-Momentum`) 6단계 변동성 정규화(`01_core_indicators.js` · `#chartSwingStrip` · AI 멘토 연동) + `#58` S티어 2종(`QLD VIX 무한매수` · `트라이팟 2.0`) 40년 배틀 21전략 편입·마찰 감사 |
| **`v4.5.0`** | `492aef7` | 팩 1 완료: 첫 화면 히어로 `NEXT EVENT` D-Day 스트립(`/api/calendar` 실시간 연동) · `01 BRIEFING ~ 06 AI LEAGUE` 순차 번호 통일 · 6개 탭 잔여 장식 이모지 전면 정리 |
| **`v4.4.0`** | `287e2a3` | `v4.0` 3단계 **장후 자동 스캔 `#67`**(`engine/morning_scanner.py` + `state/morning_scan.json` + `#morningScanCard` 아침 `관심/보류/패스` 로컬 체크리스트 + 히어로 칩). 텔레그램 연동은 서랍 보관(`ROADMAP.md` 기록) |
| **`v4.3.0`** | `448be8d` | `v4.0` 2단계 **과적합 방어막**(`engine/weekly_evolution.py`): CPCV 15폴드(정제6일·엠바고6일·PBO 45% 컷) + 보상해킹 방지(한방향 편향·과신·마찰 적자반전 감점) + 4대 국면 라우터 + `#byFingerCard` 요약 패널 |
| **`v4.2.0`** | `310990f` | 40년 배틀 주간완충 실전개선 2종 추가(`변동성2선` 실전 `1,004.9억→2,931.3억` +192%, `궁극바벨` `1,311.1억→1,859.1억`) + 노이즈게이트 3단계 출처별 5일 사후 적중률·신뢰 가중치 자동 학습 + `.github/ISSUE_TEMPLATE/ai_qa_report.md` |
| **`v4.1.3`** | `f059596` | 관심종목 표(`#watchBody`) 마우스 드래그 앤 드롭 순서 변경(`⋮⋮` 핸들 + 드롭 가이드선 + 로컬/클라우드 자동 저장 + 차트 사이드바 즉시 동기화) 및 코스닥(`.KQ`) 원화 표기 보정 |
| **`v4.1.2`** | `79f5ffd` | `api/chart.js?action=search` `fetchJsonWithTimeout` 반환값 핫픽스 → 라이브 한글·미국 전 종목 자동완성 검증 완료 |
| **`v4.1.1`** | `a8a83d7` | 한글·글로벌 전 종목 실시간 자동완성 드롭다운(`.ac-dropdown` — 상단/차트/워치리스트 4곳, `↑↓Enter`) + `api/chart.js?action=search` (네이버+야후 실시간 검색, 12/12 유지) + 한글 엔터 즉시 티커 변환(`삼성전기` → `009150.KS`) |
| **`v4.1.0`** | `c38e8ec` | 뮤즈 목업 기반 UI 리디자인(`#orchHeroCard` 2단 판단·참고비중 + 4-KPI 모노 스트립 · `? 설명` 접기 · 모바일 6개 SVG 독 · 이모지 절제 · `도박사/꿀벌/명예의전당` 전문 용어 격상) + `narrative_refiner.py` 아카이브 5,000건 / Apps Script 12종 RSS · 2,000줄 보관 상향 |
| **`v4.0.0`** | `5cef06a` | `v4.0` Phase 1 **Market Reality Verifier (현실 마찰 비용 검증기)**: `engine/reality_verifier.py` 신설 + 40년 배틀 17전략 Gross vs Net(왕복 0.20~0.30%) 마찰 잠식·회전율 감사 및 Net/Gross 토글 + 13인 AI 리그 `By finger` 실전 차감 PnL/마찰 판정 (자동매매 0%) |
| **`v3.9.11`** | `f0e7984` | 뮤즈 평가 2단계 완료: 브리핑 첫 화면 핵심 3카드(`결론` 히어로+3근거 연결 · `시황` · `신호등`) 집중 + `판정`/`검증` 기본 접힘(`#briefMoreDrawer`), `거시·툴` 3소탭(`#macroSubNav`: 거시 핵심 / 심리·토론 / 밸류·엔캐리·툴), 모바일 `.kpi-num` 여백 정리 |
| **`v3.9.10`** | `07f3838` | PC 와이드 차트 좌측 공백 수정: `resizeAllCharts()`에서 컨테이너 폭이 20px 이상 바뀔 때 `fitContent()` + RSI/MACD 범위 동기화로 캔들이 좌·우 100% 꽉 차게 정렬 |
| **`v3.9.9`** | `9aa49d8` | PC 와이드(1920px) 차트 우측 검은 공백·S/R 라벨 이탈 수정: `#chartContainer`에 `ResizeObserver` 부착해 탭 전환·사이드바 토글 시 메인/RSI/MACD/작도 캔버스 폭 100% 즉시 동기화 |
| **`v3.9.8`** | `09ec172` | 모바일 차트 `#drawCanvas`(S/R·VPVR·작도) 정렬 핫픽스: `.tv-legend-stack`을 `.chart-main-wrap` 밖(`.tv-center`)으로 분리해 모바일 범례와 S/R 선 겹침 완전 제거 |
| **`v3.9.7`** | `7b445d8` | 뮤즈 모바일 평가 1단계: 모바일 실전 모드 갇힘 해결(`#depthModeBtn` 상시 노출+1줄 복귀 바), VIX 단일화(신호등/시황/VRP 마감 통일+티커 `LIVE 실시간`), `CONNECTED_EMPTY`/`NaN` 한글화, 중복 섹션번호→한글 배지 통일, 모바일 차트 범례 상단 분리 |
| **`v3.9.6`** | `7a8bc28` | 차트 우측 가격축 정리: 일반 모드 `MA20/60/200` 끝값 배지 숨김(값은 `#maLegLabel` 범례에 유지, 클린 스윙 `MA5/20/60` 및 S/R·RR 가격선 라벨 유지) |
| **`v3.9.5`** | `0a8b6bf` | Track B `Macro_Bee_Inbox` 실연결(토큰 게이트 검증·Secrets·`CONNECTED_EMPTY`), `AUTH_ERROR` 상태 분리, 차트 우측 축 라벨 정리(`title` 제거+`alignLabels`), `#t3LenBadge` legend 이동, 푸터 `(제4원칙)` 표기, `secrets/` 비민감 인벤토리 최신화 |
| **`v3.9.4`** | `4e9c429` | 전수 감사 · 파이프라인 병목/잼/재실행 결함 수정(`data_collector`/`v6_64yr`/`macro_v39d_pack`/`narrative_refiner`/`weekly_evolution.yml`), 4원칙 비자문 말투 최종 정리, `verify_terminal.py` 강화, 문서/롤백 인벤토리 완전 동기화 |
| **`v3.9.3`** | `1f66933` | `v3.9-D`: 공식 미국 4대 축 2×2 · S&P500 vs EPS · 엔캐리(일본 재무성 JGB) · AI 리그 13인 & `By finger` · 오답 회귀 게이트 · CODEF/쿠콘 조사 · `02a`/`render_sections_v39d.py` 분할 |
| **`v3.9.2`** | `0b1f925` | `v3.9-C`: A+B 하이브리드 노이즈게이트(`narrative_refiner.py`) · 테마 보드 진화(`POST /api/themes`, 스파크라인/Top 30/선도 vs 후발) · `🌱 입문 / ⚡ 실전` & 한은 800선 사전 |
| **`v3.9.1`** | `fd1ba3a` | `v3.9-B`: 차트 독립 `2종목 맞대결` · 어닝스/간이 DCF/산업→수혜주 · 컨디션 바/`TP1·TP2` · 일봉 캔들(`#70`) · 현물 `1x` 포함 변동성 드래그(`#74`) *(직후 `9d1f37d` `stock-analysis-pro` 스킬 추가)* |
| **`v3.9`** | `ef6c88f` | `v3.9-A`: Read-Only 통합 자산 스키마 · 어댑터 A(캡처/CSV+Diff+`failure_journal` 2축) · 어댑터 B(KIS/키움 조회전용 BYOK Stateless 프록시+AES-GCM) · `내계좌` 통합 뉴스(`/api/holding-news`) |
| **`v3.8.1`** | `95e39e5` | ZBT 인라인 스트립 + `BRAIN_CTX` 연동, 대원칙 4번 최하단 법적 푸터(`#terminalLegalFooter`), 비자문 「날씨·자리 브리핑」 말투 확정 |
| **`v3.8`** | `6315a70` | 3대 원칙·5대 기둥 로드맵 전면 개편, 보안 잠금(CORS `403`·속도제한·헤더·Supabase 권한), 크래시 방지 파이프라인(`pipeline_utils`), 공식 WSJ ZBT+VRP, 40년 배틀 v2(17전략·Martin/UPI·`S/A/B/D`), `failure_journal`, `SIMULATION` 배지/`Skip` 로그, 볼린저(20)+거래량 필터 |
| **`v3.7.2`** | `34fdcd2` | `api/_shared.js` 공용화(404 블랙리스트), 이중 캐시 + 멀티 스샷 1회 배치, Yahoo 2분 캐시/슬라이싱, 지연 탭 로딩, Wilder RSI/공통 ATR14, 평일 6회 Actions 최적화 |
| **`v3.7.1`** | `0a08fff` | PC 차트 우측 여백/모바일 좌측 정렬 수정, 4모델 Gemini 폭포수 + `503` 무중단 정량 폴백 |
| **`v3.7`** | `4c082a9` | `Stock AI Mentor`(`api/stock-mentor.js`), 보유 매수근거(`thesis`) 재검증, 클린 스윙(5·20·60), `< 1/N >` 순회, 변동성 드래그, FOMC 2단 렌즈, `재정경제부` 매핑 |
| **`v3.6.3`** | `dd4984c` | M7 실적 7종 전체 표시 + PCE 캐시 자가복구 |
| **`v3.6.2`** | `1458c42` | NY Fed/BLS/BEA 공식 캘린더 실적치 + M7 Q4 실적, X-Ray 현금/충격 슬라이더, 파이프라인 버그 수정 |
| **`v3.6.1`** | `416604b` | X-Ray 섹터 정확 티커 매칭 수정 (`QQQ`/`INVESCO` 오분류 제거) |
| **`v3.6`** | `a944aed` | 멀티 시그널 레이더, 차트 VPVR/S/R/1:2 RR 작도, 거시 캘린더, 포트폴리오 X-Ray |
| *이전 태그* | — | `v3.5.3`, `v3.5.2`, `v3.5.1`, `v3.5` (및 초기 `v1.0`~`v3.4.2`) |

### B. 로컬 스크래치 사전 백업 폴더
- **현재 세션 (`v3.9.5 ~ v3.9.11`):** `C:\Users\park\.gemini\antigravity\brain\6d180380-42f7-4199-8e25-f952564b8db3\scratch\`
  - 보유 백업본: `backup_v3.9.4` (9개) · `backup_v3.9.5` (5개) · `backup_v3.9.6` (11개) · `backup_v3.9.8` (5개) · `backup_v3.9.9` (5개) · `backup_v3.9.10` (9개)
- **이전 세션 (`v3.8.1 ~ v3.9.4`):** `C:\Users\park\.gemini\antigravity\brain\1c4a995e-9f85-420a-87f8-c4ca5b77f852\scratch\`
  - 보유 백업본: `backup_v3.8_doc_sync` (4개) · `backup_v3.8.1` (12개) · `backup_v3.9` (11개) · `backup_v3.9.1` (10개) · `backup_v3.9.2` (14개) · `backup_v3.9.3` (14개) · `backup_v3.9.4` (22개)
- **이전 세션 (`v3.5.2 ~ v3.8`):** `C:\Users\park\.gemini\antigravity\brain\8e6ade26-8853-4feb-a328-6a0aae9cc8ba\scratch\`
  - 보유 백업본: `backup_v3.5.2_*` (8개) · `backup_v3.5.3_*` (11개) · `backup_v3.6.1_*` (15개) · `backup_v3.6.3_*` (11개) · `backup_v3.7_*` (8개) · `backup_v3.7.1_*` (21개) · `backup_v3.7.2_*` (28개) · `backup_v3.8_docs_*` (2개)

### C. 1줄 롤백 명령
```powershell
# 특정 태그의 소스만 안전하게 되돌리기 (권장 — Git 이력 보존)
git checkout v3.7.2 -- engine/ web/ api/ docs/index.html
# 또는 특정 파일만 복구:
git checkout v3.7.2 -- engine/orchestrator.py
```
*(주의: `git reset --hard <tag>`는 이후 커밋을 되돌리므로 명시적 확인 후에만 사용)*

---

## 4. 완료 작업물 vs 마스터 로드맵 (`ROADMAP.md`) 비교표

| 마스터 기둥 | 완료 (`v3.6`~`v3.9.4`) | 선택 후속 | 다음 단계 (`v4.0+`, 명시적 요청 시) |
|---|---|---|---|
| **기둥 1. 철학·설명 깊이·파트너십** | 4대 불변 원칙 고정, `/compact` 규칙, **`🌱 입문 / ⚡ 실전` 설명 깊이 스위치**, **한은 800선 사전·Q&A**, 제1원칙 역질문, `stock-analysis-pro` 스킬 | 안티그라비티 활용 코칭(`#42~47`) 지속 | 지속적 대화 품질/역질문 개선 |
| **기둥 2. 스윙·차트·AI 비서** | `Stock AI Mentor`, 클린 스윙(`5·20·60`+라벨), 볼린저(20)+거래량, **`내계좌` 통합 뉴스(`/api/holding-news`, `#1`)**, **독립 `2종목 맞대결` · 어닝스/간이 DCF/산업→수혜주(`#68`)**, **일봉 캔들(`#70`)**, **컨디션 바/정배열/`TP1·TP2`/`#36~37`**, **현물 `1x` 포함 변동성 드래그(`#74`)** | — | 분봉 인트라데이 VWAP 확장(`#70` 서류함) |
| **기둥 3. 거시·브레드스·배틀** | 한은 워싱턴/뉴욕 2단, `재정경제부`, **WSJ ZBT 인라인+`BRAIN_CTX`**, VRP, **배틀 v2(17전략)**, **미국 4대 축 2×2(`#14~15`)**, **S&P500 vs EPS(`#40`)**, **엔캐리 프록시(`#41`, 일본 재무성 JGB)**, **AI 리그 13인(`HAA`/200일선/변동성 타겟, `#56,#58`)** | WSJ ZBT 10일 누적 관측 | AI 리그·진화 루프 고도화 |
| **기둥 4. 테마 수급 & 노이즈게이트** | **A+B 하이브리드 노이즈게이트(`narrative_refiner.py`, 재실행 중복 방지+단어경계 정규식+`AUTH_ERROR`)**, **`Macro_Bee_Inbox` Track B 실연결(`CONNECTED_EMPTY`, ID `1vuz3VDSv0WmmUnlqIQ_Fv8a3owZCqHhgAEnr8Rr8gyk`)**, **`#noiseGateCard`+신뢰배지**, **테마 보드 진화(`POST /api/themes`, 강도·스파크라인·3일 지속성·Top 30·역할배지·선도 vs 후발·JSON·클린모드)** | *(선택)* Gmail `macro-bee` 라벨 자동 수집 트리거 | 출처별 사후 적중률 가중치 자동 학습 · 구조 C(여유 시) |
| **기둥 5. 보안·실계좌 스캔·자동매매** | 보안 잠금(`#4`, `12/12` 한도 가드), 크래시 방지 파이프라인(병렬 FRED·`threads=False`·원자적 I/O·CI 크래시 방지), **`v3.9` Read-Only 통합 자산 조회**(어댑터 A 캡처/CSV+Diff+`failure_journal` 2축, 어댑터 B KIS/키움 BYOK Stateless 프록시+AES-GCM), **`By finger` 성과표**, **치명적 오답 회귀 게이트**, CODEF/쿠콘 조사, 비자문 「날씨·자리 브리핑」 말투 마감, **로컬 `secrets/` 비민감 인벤토리 최신화 완료** | — | **`Market Reality Verifier`**, **`CPCV`/보상해킹 방지/국면 라우터/RD-Agent**, 반자동 승인(`#67`) → `KIS` `PAPER → LIVE` |
| **상시 참고 서류함 (폐기 없음)** | `#5`, `#74` 실전 반영 | `#48`, `#70`(분봉), `#76`(`TS-Momentum` 6단계) 지속 참조 | 구조 C(방문자용 즉석 아티클 해석) 비용 여유 시 재제안 |

---

## 5. 다음 새 대화 상세 작업 방향 (`v3.9-A ~ D` 4팩 실행 순서 — `ROADMAP.md` 100% 동기화)

### Priority 0 — 1분 헬스체크 (매 새 세션 확인)
- `state/market_breadth.json` (WSJ 공식 NYSE 일봉 정상 누적 여부 — 현재 `2/10일`)
- `state/pipeline_health.json` (현재 `16/16 OK` 유지 여부)
- `state/failure_journal.json` (주간 진화 후 기각 기록 정상 적재 여부)

### `v3.9-A` (`✅ v3.9 완료`) — Read-Only 통합 자산 조회 & 보유종목 AI 비서
- `UnifiedWealthSchema` + 어댑터 A(카카오페이·토스·은행·보험 Zero-Storage 캡처/CSV + 스냅샷 Diff) + 어댑터 B(KIS·키움 조회전용 BYOK + 주문 URL 원천 차단 Stateless 프록시 + AES-GCM 암호화 백업) + `failure_journal` 2축 복기 + `내계좌` 보유종목 통합 뉴스 AI 비서(`#1`) 완료.

### `v3.9-B` (`✅ v3.9.1 완료`) — 차트 · 스윙 멘토링 심화 팩
- **`차트` 탭 독립 `2종목 맞대결 비교` + AI 첨언(`#68` 4위)** (`AI 멘토링` 하위 X) 완료
- **주식 분석 5대 스킬 나머지(`#68` 2·3·5위):** 어닝스 요약 · 간이 DCF · 산업→수혜주 리서치 웹 UI 완료 *(원할 시 AGY 전용 스킬 병행)*
- **일봉 캔들 패턴 해설(`#70`)**, **상단 시장 컨디션 칩 · 정배열 점수 · `TP1/TP2` 분할선 · 상·하방 시나리오 참고 확률(`#36~37`)**, **현물(`1x`) 포함 변동성 드래그 기반 보유 vs 재진입 멘토링(`#74`)** 완료 → 다음 차례 **`v3.9-C`**

### `v3.9-C` (`✅ v3.9.2 완료`) — 테마 진화 · 꿀벌 노이즈게이트 · 설명 깊이 팩
- **A+B 하이브리드 노이즈게이트 (`engine/narrative_refiner.py`, `docs/WORKSPACE_BEE_SETUP.md`, `#noiseGateCard`):** Track A 자체 공식 수집 + Track B Google Sheets `Macro_Bee_Inbox` 브릿지(미연결 시 `STANDBY` 정직 표기), 방문자 AI 추가 과금 0원, `state/narrative_archive.jsonl` 학습 로그 누적, 뉴스·폴리마켓·거시토론 신뢰 배지 적용 완료 *(방문자용 즉석 해석 창구인 구조 C는 서랍 깊은 곳에 보관)*.
- **테마 보드 진화 (`#38,#50,#73`):** `POST /api/themes` AI 해설 다중화(`12/12` 라우트 한도 유지), `테마 강도(0~100)`·미니 SVG 스파크라인·3일 지속성·거래대금·역할 배지(`👑 대장/🎯 직접/🔗 수혜`)·`JSON` 백업/복원·`🧹 클린모드`·`거래대금 Top 30`·`선도주 vs 후발주` 병렬 비교(`2종목 맞대결` 1클릭 연결) 완료.
- **초보자/고수 설명 깊이 이원화 (`#11~12,#16,#69`):** 상단 `🌱 입문 / ⚡ 실전` 스위치(`04c_glossary_and_depth.js`) + **한은 경제금융용어 800선** 48개 핵심 풀이 팝오버·검색 사전·Q&A 8종(0원) 완료 → 다음 차례 **`v3.9-D`**.

### `v3.9-D` (`✅ v3.9.3 완료`) — 거시 · AI 리그 · 검증 · 구조 정제 팩 (**`v3.9` 시리즈 마감!**)
- **`engine/macro_v39d_pack.py` + `state/macro_deep_snapshot.json`:** 공식 원천 미국 4대 거시 축 2×2(`#14~15`: BEA/BLS/NY Fed), **S&P 500 vs EPS 장기 로그 SVG(`#40`, Shiller+BEA)**, **엔캐리 청산 정량 경보(`#41`, Yahoo+일본 재무성 공식 JGB)** 완료
- **AI 리그 13인 확장 & `By finger`(`#34,#56,#58,#72`):** `E11_HAA_Defense`/`E12_MA200_TrendFilter`/`E13_VolTargeting` 편입 + 5일 모의 거래 귀속표(`#byFingerCard`) 완료 *(다음 정기 Actions 실행부터 실측 수치 자동 누적)*
- **`weekly_evolution.py` 치명적 오답 회귀 게이트(`failure_journal` 연동):** 스트레스 구간 `BSS -0.5pt` 방어 시에만 승격 통과 완료
- **`docs/MYDATA_B2B_RESEARCH.md`:** CODEF·쿠콘 비용/요건/신용정보법·개인정보보호법 사전 조사 완료 (무료 웹은 어댑터 A/B 유지)
- **안전 분할 리팩토링 & 비자문 톤 마감:** `02_chart_and_draw.js` → `02_chart_and_draw.js` + `02a_draw_and_vpvr.js`, `engine/render_sections_v39d.py` 분리, `macro_economist_debate.py` 옛 `"권장"` 제거, `verify_terminal.py` 비자문 가드 추가 완료
- **다음 차례 (`v5.0` 5-1~5-4 골격 전체 완료 · `v5.3.0` · 2026-12-31):**
  1. **실제 마스킹 카카오페이/토스 CSV 1회 실전 검산** *(EUC-KR/CP949 폴백 회귀 확인 포함 · 필요 시 `중복 제외 행 강제 포함` 선택지 검토)*
  2. **(4~6주 표본 숙성)** `state/source_evaluation.json` 100건 달성 시 선행성·신규성·방향성(95% Wilson CI) 자동 활성화 · `state/rd_shadow_ledger.jsonl` 20~60거래일 섀도 검증 후 사람 승인 게이트 검토
  3. *(여유 시)* 무료 `FRED_API_KEY` 1개 GitHub Secrets 등록 (`HY/IG OAS` 2건 대체 경고 → 0건)
  *(텔레그램 `#67` · KIS 자동매매는 서랍 보관 유지 · 뮤즈 1시간 자동 배포 감시는 토큰 절약을 위해 미설정 유지)*
- **완료된 후속:** ✅ Google Sheets `Macro_Bee_Inbox` Track B 실연결(`CONNECTED_EMPTY`, ID `1vuz3VDSv0WmmUnlqIQ_Fv8a3owZCqHhgAEnr8Rr8gyk`), ✅ 로컬 `secrets/` 비민감 인벤토리 최신화, ✅ AI 리그 13인 실전 반영(`변동성 타겟팅` 1위)

---

## 6. 운영 가드레일 (필수 유지)
- **커밋 금지 로컬 경로:** `data/`, `outputs/`, `secrets/`, `engine/kis_paper_trader.py`
- **클라우드 `state/` 보호:** 오래된 로컬 `data/*.parquet`로 클라우드 `state/daily_briefing.json` 등을 덮어쓰지 말 것.
- **환경:** Windows PowerShell 5.1(`;` 사용, `&&` 금지), `.venv\Scripts\python.exe`, `node`/`npx` 미설치.
- **필수 검증:** 코드 수정 후 HTML 재빌드 + `.venv\Scripts\python.exe scripts\verify_terminal.py` (`ALL CHECKS PASSED`, 5/5 보안·무결성 검사 통과).
