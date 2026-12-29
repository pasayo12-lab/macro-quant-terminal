# Google Workspace 꿀벌 우체통 (`Macro_Bee_Inbox`) 연동 가이드

> **역할:** 방문자가 API 비용을 쓰지 않도록(0원), **운영자(우리)의 백단 정보 창고(Track B)**로만 사용합니다.  
> **구조:** `[Track A 자체 공식 수집]` + `[Track B 구글 시트 꿀벌 우체통]` → **`engine/narrative_refiner.py` 교차검증·노이즈게이트** → 웹 방문자는 **정제된 최종 결과물(`state/narrative_feed.json`)만 읽기 전용**으로 봅니다.

---

## 1. Google Sheets 우체통 (`Macro_Bee_Inbox`) 7컬럼 규격

Google Drive에 **`Macro_Bee_Inbox`**라는 이름의 스프레드시트를 만들고, 첫 번째 시트 이름(`Inbox`)의 **1행 헤더**를 아래 7칸으로 맞춥니다.

| A | B | C | D | E | F | G |
|---|---|---|---|---|---|---|
| `timestamp` | `source_type` | `channel` | `title` | `raw_text` | `url` | `ticker_tags` |
| 날짜(예: `2026-12-29 07:30`) | `manual` / `gemini` / `muse` / `newsletter` | 채널명(예: `스레드`, `Gemini Gem`, `하나증권`) | 제목 1줄 | 핵심 내용 요약 | 원문 링크 | 관련 티커(예: `NVDA,000660.KS`) |

*(한글 헤더 `날짜 / 출처 / 채널명 / 제목 / 핵심내용 / 링크 / 관련티커`로 만들어도 `engine/narrative_refiner.py`가 자동으로 인식합니다.)*

---

## 2. 무료 Google Apps Script (20줄 브릿지 — 시트 비공개 유지)

스프레드시트 상단 **`확장 프로그램 → Apps Script`**에 아래 코드를 붙여넣고 저장합니다.  
*(시트를 인터넷 전체에 공개하지 않아도, 비밀 토큰 `BEE_INBOX_TOKEN`이 맞는 GitHub Actions만 안전하게 읽어갑니다.)*

```javascript
// 1) 프로젝트 설정 -> 스크립트 속성(Script Properties)에 BEE_INBOX_TOKEN을 추가하세요.
function doGet(e) {
  const token = (e && e.parameter && e.parameter.token) || "";
  const expected = PropertiesService.getScriptProperties().getProperty("BEE_INBOX_TOKEN") || "";
  if (!expected || token !== expected) {
    return ContentService.createTextOutput(JSON.stringify({ error: "unauthorized" }))
      .setMimeType(ContentService.MimeType.JSON);
  }
  const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheets()[0];
  const values = sheet.getDataRange().getValues();
  if (values.length < 2) {
    return ContentService.createTextOutput(JSON.stringify({ rows: [] }))
      .setMimeType(ContentService.MimeType.JSON);
  }
  const headers = values[0].map((h) => String(h).trim());
  const rows = values.slice(1).slice(-30).reverse().map((r) => {
    const obj = {};
    headers.forEach((h, i) => { obj[h] = r[i]; });
    return obj;
  });
  return ContentService.createTextOutput(JSON.stringify({ rows }))
    .setMimeType(ContentService.MimeType.JSON);
}

// 2) 선택: Gmail 라벨 "macro-bee"로 들어온 외부 AI(뮤즈)/뉴스레터 메일을 시트에 자동 적재
//    트리거(시계 아이콘)에서 매 1시간마다 실행하도록 등록하면 자동 꿀벌 우체통 완성!
function syncMacroBeeEmails() {
  const label = GmailApp.getUserLabelByName("macro-bee");
  if (!label) return;
  const done = GmailApp.getUserLabelByName("macro-bee-done") || GmailApp.createLabel("macro-bee-done");
  const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheets()[0];
  const threads = label.getThreads(0, 15);
  threads.forEach((th) => {
    const msg = th.getMessages()[th.getMessageCount() - 1];
    sheet.appendRow([
      Utilities.formatDate(msg.getDate(), "Asia/Seoul", "yyyy-MM-dd HH:mm"),
      "muse",
      msg.getFrom().slice(0, 40),
      msg.getSubject().slice(0, 140),
      msg.getPlainBody().replace(/\s+/g, " ").slice(0, 380),
      "",
      "",
    ]);
    th.removeLabel(label).addLabel(done);
  });
}
```

**배포 방법:** 우측 상단 **`배포 → 새 배포 → 웹 앱`**, 액세스 권한 **`모든 사용자`** 선택 → 발급된 `https://script.google.com/macros/s/.../exec` 주소를 복사합니다. *(비밀 토큰 검사 덕분에 URL만 알아서는 읽을 수 없습니다.)*

---

## 3. 3가지 투입구 연결 방법

1. **수동 투입 (3초 컷):** 시트 메뉴 **`도구 → 새 양식 만들기`**로 구글 폼을 연결하고 폰/PC 북마크에 저장해 두면, 좋은 스레드·기사·찌라시를 보자마자 복붙→전송으로 시트에 1줄씩 쌓입니다.
2. **Gemini Pro (유료 계정):** 맞춤 **Gem**(매크로·반도체·정책 꿀벌)이나 **Deep Research** 실행 후 기본 버튼 **`Sheets로 내보내기`** 또는 **`Docs로 내보내기`**를 사용해 `Macro_Bee_Inbox` 시트나 지정 Drive 폴더에 적재합니다.
3. **뮤즈(Muse) & 증권사 뉴스레터:** Gmail에 **`macro-bee`** 라벨과 필터를 만들고 위 `syncMacroBeeEmails()` 시간 트리거를 켜두면, 내 메일로 도착한 리포트가 자동으로 시트에 적재됩니다.
4. **Antigravity 직접 점검:** 이미 설치된 **Google Sheets / Google Drive 플러그인**으로 대화 중 *"Macro_Bee_Inbox 최신 글 읽어서 같이 팩트체크하자"*라고 요청하시면 바로 읽어서 `state/bee_inbox_manual.json`이나 정제 리포트에 반영할 수 있습니다.

---

## 4. GitHub Actions 자동 연결 (PC 꺼져도 365일 작동)

GitHub 저장소 → **`Settings → Secrets and variables → Actions`**에 아래 2개(선택 3개)만 추가하면 됩니다.

| Secret 이름 | 넣을 값 | 비고 |
|---|---|---|
| `BEE_INBOX_URL` | 2단계에서 배포한 Apps Script `/exec` URL | 미설정 시 `Track B: STANDBY` 정직 표기 |
| `BEE_INBOX_TOKEN` | 스크립트 속성에 넣은 나만의 긴 랜덤 토큰 | 절대 코드/채팅에 노출 금지 |
| `GEMINI_API_KEY` | *(선택)* 배치 1회 한글 요약·교차검증용 Gemini 키 | 미설정 시 정량 룰 기반 자동 분류(0원) |

> **보안 원칙 (4원칙):** 금융사 로그인 정보·API 실전 키·개인정보(PII)는 절대 시트나 GitHub에 넣지 마세요.
