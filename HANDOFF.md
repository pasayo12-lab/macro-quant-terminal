# Macro Quant Terminal — Session Handoff (`HANDOFF.md`)

> **내일 새 대화 시작 방법:** 안티그라비티에서 `+`(새 대화) 클릭 → **`HANDOFF.md 보고 이어서 작업하자`** 입력  
> *(작업 폴더 `C:\Users\park\.gemini\antigravity\scratch\macro-valley-model` 열기 권장 — `AGENTS.md`와 `.agents/skills/release-terminal/` 자동 로드)*

---

## 1. 핵심 원칙 & 협업 규칙 (가장 먼저 숙지)
- **3대 불변 원칙 (`AGENTS.md`):**
  1. **1원칙 — "그래서 수익이 되는가?" (`#71`):** 모든 기능·지표·AI 판정은 매수/매도/보유/대기 의사결정에 직결.
  2. **2원칙 — "정확한가?":** 공식 거래소·공공 원천만 사용(대용 추정 금지), 사실 vs 가정 분리(`#59~66`), `SIMULATION / PAPER / LIVE` 투명 표기(`#34, #72`).
  3. **3원칙 — "속도":** 짧은 타임아웃, 다층 캐시, 원자적 파일 저장, 파이프라인 병목·잼·크래시 덤프 원천 차단.
- **사용자 케어 & 파트너십 톤:**
  - 사용자는 5년간 심한 브레인포그/두통을 관리 중 → **답변은 차분하고 짧고 명확하게(인지 부하 최소화)**.
  - 스터디 자료는 **임의로 보류/폐기하지 않고** 항상 사용자 의도를 확인하며, 결정 시 제1원칙 역질문(`#59~66`)을 함께 제시.
  - 마일스톤마다 **`/compact` 타이밍 알림** + **안티그라비티 실전 활용 팁 1가지(`#42~47`)** 공유.
- **AI 키 정책:** 현재 **Gemini + 정량 엔진 자동진단 폴백** 유지. 무료 한도가 실제로 막힐 때만 사용자에게 무료 백업 키(예: Groq) 검토 요청.

---

## 2. 현재 라이브 스냅샷 (`v3.8`)
- **Version:** `v3.8` (`engine/config.py`의 `TERMINAL_VERSION` 단일 진실 소스)
- **Branch / Commit / Tag:** `main` / `6315a70` / `v3.8` (문서 업데이트 커밋 추가)
- **Live Vercel:** https://macro-quant-terminal.vercel.app *(HTTP 200 · 보안 헤더 적용 · 가짜 Origin `403` 차단 · API 전종 OK)*
- **GitHub Pages Mirror:** https://pasayo12-lab.github.io/macro-quant-terminal/
- **Supabase:** `macro-quant-terminal` (ref `yugmefcgtawwtgfxvmpj`, `ap-northeast-2`, owner-only RLS, `public.rls_auto_enable()` 실행 권한 회수 완료 → `SECURITY DEFINER` 경고 **0건**)
- **Installed Plugins:** `find-skills`, `github`, `supabase`, `vercel-plugin`, `lightweight-charts`, `web-design-guidelines`
- **Workspace Skill:** `.agents/skills/release-terminal/SKILL.md`
- **Study Archive:** `D:\ai study\macroeconomy` (**75개 파일** — `#27` 오캡처 사진 2026-12-29 삭제 완료) · 마스터 매트릭스: `C:\Users\park\.gemini\antigravity\brain\8e6ade26-8853-4feb-a328-6a0aae9cc8ba\study_review_matrix.md`

---

## 3. 롤백 · 백업 전체 인벤토리 (3중 안전망)

### A. Git 태그 / 커밋 롤백 목록 (최근 핵심 버전)
| 태그 | 커밋 | 핵심 변경 요약 |
|---|---|---|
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
- 경로: `C:\Users\park\.gemini\antigravity\brain\8e6ade26-8853-4feb-a328-6a0aae9cc8ba\scratch\`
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

| 마스터 기둥 | 완료 (`v3.6`~`v3.8`) | 다음 우선 (`v3.9`) | 후속 / 확장 (`v4.0+`) |
|---|---|---|---|
| **기둥 1. 철학·설명 깊이·파트너십** | `AGENTS.md` 3대 원칙 고정, `/compact` 규칙, 1줄 요약→드릴다운, 제1원칙 반대논리(`stock-mentor`) | **초보자/고수 설명 깊이 이원화** (단일 데이터 + 계층형 출력 논의), 안티그라비티 활용 코칭(`#42~47`) 지속 | 지속적 대화 품질/역질문 개선 |
| **기둥 2. 스윙·차트·AI 비서** | `Stock AI Mentor`, 클린 스윙(`5·20·60`+라벨 `#2,#13`), **볼린저(20)+거래량(`#5`)**, `< 1/N >` 순회, 매수근거(`#68` 1위), VPVR/SR/1:2 RR, 변동성 드래그 경고 | **`내계좌` 통합 뉴스 AI 비서 피드(`#1`)**, **독립 `2종목 비교` + 주식 분석 5대 기능(`#68`: 어닝스/간이 DCF/산업→수혜주)**, 일봉 캔들 해설(`#70`), 정배열/`TP1·TP2`(`#36~37`), 현물 포함 변동성 드래그 멘토링(`#74`) | 분봉 인트라데이 확장(`#70` 재참고) |
| **기둥 3. 거시·브레드스·배틀** | 한은 워싱턴/뉴욕 2단(`#8~10`), `재정경제부`(`#69`), 공식 WSJ **ZBT + Event Study(`#3,#51~55`)**, 동일기준 **VRP(`#74`)**, **배틀 v2**(`17전략·Martin/UPI·S/A/B/D·HAA·다자산200MA·TQQQ변동성25%`, `#56,#58`) | 미국 4대 거시 축 2×2(`#14~15`), 한은 용어 800선 쉬운 툴팁·블로그(`#11~12,#16,#69`), S&P500 vs EPS(`#40`), **엔캐리 청산 정량 프록시(`#41`)**, **`#56/#58` AI 리그 전문가 편입·대결** | AI 리그·진화 루프 고도화 |
| **기둥 4. 테마 수급 & 노이즈게이트** | 실시간 KR/US 테마 수급 보드(`/api/themes`), **`state/narrative_feed.json` 계약 로더** | **꿀벌 수집(뮤즈·피클·듀엣 등) → Google Workspace 스테이킹 → 노이즈게이트 정제 파이프라인(`#35,#39,#41,#49`)**, 테마 보드 진화(`#38,#50,#73`: 강도/대장주/JSON/클린모드/상위30+3일 지속성 논의) | 출처별 사후 적중률 가중치 자동 학습 |
| **기둥 5. 보안·실계좌 스캔·자동매매** | 보안 전면 잠금(`#4`: CORS `403`, 속도제한, 헤더, 타임아웃, Supabase RPC 회수), 크래시 방지 파이프라인(`pipeline_utils`), `failure_journal`(`#75`), `SIMULATION` 배지 & `Skip` 로그(`#34,#72`) | **★ 실계좌 스캔 1단계: 카카오페이증권 MTS 전용 스캔 + 스냅샷 Diff + 실계좌 주문표(트랙 A/B 법적 가드레일)**, **`By finger` 성과 귀속표 UI(`#34,#72`)**, **치명적 오답 엣지 케이스 자동 회귀셋**, **대형 파일 분할**, Gemini-only 정책 유지 | **`Market Reality Verifier`(수수료·세금·슬리피지)**, **`CPCV`·보상해킹 방지·국면 라우터·RD-Agent 실험실**, 반자동 승인(`#67`) → 공식 Open API(`KIS`) `PAPER → LIVE` |
| **상시 참고 서류함 (폐기 없음)** | `#5` 1차 구현, `#74` VRP/드래그 1차 구현 | `#48`(단순추세>복잡오실레이터 교훈), `#70`(캔들/VWAP), `#76`(`TS-Momentum` 6단계 & 변동성 정규화) 지속 참조 | 자동매매 필터 설계 시 재검증 |

---

## 5. 내일 새 대화 상세 작업 방향 (`v3.9` 실행 순서)

### Priority 0 — 1분 헬스체크 (맨 먼저 확인)
- GitHub Actions 정기 실행 이후 최신 상태 파일 점검:
  - `state/market_breadth.json` (WSJ 공식 NYSE 일봉이 `1/10일` 이상 정상 누적 중인지)
  - `state/pipeline_health.json` (모든 단계 `OK`, 잼/크래시 없음)
  - `state/failure_journal.json` (주간 진화 후 기각 기록 정상 적재)
  - `docs/40yr_strategy_battle.html` (17전략 + `Martin/UPI` + `S/A/B/D` 티어 반영 여부)

### Priority 1 — ★ 신규 최우선: 실계좌 스캔 (카카오페이증권 1순위 · 법적 2-트랙 준수)
> **법적·보안 절대 원칙 (`ROADMAP.md` 참조):**
> - **금지:** 신용정보법 위반 ID/PW·인증서 무단 스크래핑, 무등록 1:1 유료 투자자문·무인가 타인 계좌 일임/자동매매(자본시장법 형사처벌), 제3자 서버 API 키 집중 보관(전자금융거래법).
> - **트랙 A (공개 무료 웹 — 100% 합법 안전선):** Zero-Storage 사용자 직접 캡처/CSV 스캔 + 스냅샷 Diff + 무료 정량 참고 체크리스트 (최종 주문은 사용자가 증권사 앱에서 직접 실행).
> - **트랙 B (본인 PC 로컬 Self-Use — 100% 합법):** 본인 계좌·본인 자본 공식 Open API(`KIS` 등) 실행 (`SIMULATION → PAPER → Market Reality Verifier → LIVE`). 사업화 시 마이데이터 허가/제휴 + 자문/일임 등록 + 코스콤 로보어드바이저 테스트베드 + 법률 자문 필수.
1. **1단계 (`v3.9` 즉시 착수 · 무료):** 사용자에게 **민감정보 가린 카카오페이증권 MTS 샘플 스샷 1~2장**(국내/미국/소수점/예수금 화면) 또는 화면 구성을 받아:
   - `api/parse-screenshot.js`에 **카카오페이증권 전용 파싱 프로파일** 추가(소수점 수량, 원화↔달러 혼용 평단가, 외화/원화 예수금, 배당/손익 정확 분리) + 거래내역 CSV 임포트 검토.
   - **스냅샷 Diff(차분 비교) 엔진** 추가: 이전 저장 스냅샷 vs 방금 스캔한 실계좌를 자동 비교해 `신규 매수 / 추가 매수 / 부분 매도 / 전량 매도 / 평단 변화`를 자동 감지 → 복기·`failure_journal` 실전 손익 로그 연동.
   - **실계좌 주문표/리밸런싱 제안서 UI:** AI 멘토·X-Ray·서킷브레이커 결과를 바탕으로 *"카카오페이증권에서 어떤 종목을 몇 주/몇 % 조절하면 좋은지"* 실행 직전 체크리스트 형태로 출력(최종 버튼은 사람이 직접 클릭).
2. **2단계 (읽기 전용 사전 조사):** 카카오페이증권은 개인용 무료 Open API를 제공하지 않으므로 **공식 금융 마이데이터 / B2B 중계 API (CODEF · 쿠콘 등)** 의 읽기 전용 자동 동기화 비용·허들·보안 요건을 조사해 보고.
3. **3단계 (`v4.0+`):** 공식 Open API 지원 증권사(한국투자증권 KIS 등, `engine/kis_paper_trader.py`)와 병행해 `SIMULATION → PAPER → 반자동 승인(#67) → LIVE` 전환 설계.

### Priority 2 — `내계좌` 통합 뉴스 AI 비서 & 주식 분석 5대 기능 (`#1, #68`)
- `내계좌` 전체 보유종목 소식·핵심 변화 통합 요약 피드(`#1`)
- `차트` 탭 내 **독립 `2종목 맞대결 비교` 메뉴 + AI 첨언**(`#68` 4위)
- **어닝스 요약**(2위), **간이 DCF 적정주가**(3위), **산업→수혜주 리서치**(5위) — 웹 기능 및 필요 시 Antigravity 스킬 병행

### Priority 3 — AI 내러티브 · 찌라시 노이즈게이트 (`#35, #39, #41, #49`)
- **꿀벌 수집 파이프라인 설계:** 외부/자동 AI 비서들(뮤즈·피클·듀엣 등)이 수집해 **Google Workspace(Drive/Sheets 플러그인)**에 스테이킹한 리포트·컨센서스·SNS 찌라시를 Antigravity/파이프라인이 정제·블러핑 필터링 후 `state/narrative_feed.json`으로 공급하는 자동화 규격 확정.
- 우선 기존 폴리마켓·공식 뉴스·한은/연준에 **"근거 있음 vs 미확인 루머"** 노이즈 라벨부터 UI에 노출.

### Priority 4 — 거시·차트·리그·테마 정제 & 리팩토링 (여유 시 순차 진행)
- 테마 보드 진화(`#38, #50, #73`: `테마 강도`, `대장주/직접수혜/수혜주`, `JSON/클린모드`, 상위 30 + 3거래일 지속성 논의)
- 미국 4대 거시 축 2×2(`#14~15`), 한은 용어 800선 쉬운 툴팁(`#11~12, #16, #69`), S&P500 vs EPS(`#40`), **엔캐리 청산 정량 프록시(`#41`)**
- **`#56/#58` 기반 AI 리그 전략 편입·대결** + **`By finger` 성과 귀속표 UI(`#34, #72`)** + **치명적 오답 엣지 케이스 자동 회귀셋**
- 일봉 캔들 패턴 해설(`#70`), 정배열 점수·`TP1/TP2` 분할선(`#36~37`), 현물 포함 변동성 드래그 보유/재진입 판단(`#74`)
- 대형 파일 분할(`engine/build_quant_command_center.py`, `web/js/02_chart_and_draw.js`) — 기능 안정 시점에 차분히 분리.
- *(후속 `v4.0` 필수 관문: `Market Reality Verifier` 수수료·거래세·슬리피지 감사 + `CPCV`/보상해킹 방지 점수식/국면 라우터/RD-Agent 독립 실험실)*

---

## 6. 운영 가드레일 (필수 유지)
- **커밋 금지 로컬 경로:** `data/`, `outputs/`, `secrets/`, `engine/kis_paper_trader.py`
- **클라우드 `state/` 보호:** 오래된 로컬 `data/*.parquet`로 클라우드 `state/daily_briefing.json` 등을 덮어쓰지 말 것.
- **환경:** Windows PowerShell 5.1(`;` 사용, `&&` 금지), `.venv\Scripts\python.exe`, `node`/`npx` 미설치.
- **필수 검증:** 코드 수정 후 HTML 재빌드 + `.venv\Scripts\python.exe scripts\verify_terminal.py` (`ALL CHECKS PASSED`, 5/5 보안·무결성 검사 통과).
