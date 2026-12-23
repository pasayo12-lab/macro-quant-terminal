# 백업 & 새 컴퓨터 1분 복구 가이드 (Backup & Restore)

## 1. 이미 클라우드(GitHub)에 자동 백업되는 항목
- 모든 AI 엔진 (`engine/*.py`, `daily_master_pipeline.py`)
- 모든 실시간 Vercel API (`api/chart.js`, `api/macro.js`, `api/polymarket.js`)
- 자동 업데이트 스케줄 (`.github/workflows/daily_update.yml`, `weekly_evolution.yml`)
- 실행 버튼 (`나만의_퀀트_상황실_열기.bat`, `전체_데이터_새로고침.bat`, `친구링크_업데이트_배포.bat`)
- 모든 패치 버전 롤백 지점 (`v1.0`, `v1.1`, `v1.2`, `v1.3`, `v1.4` ...)

## 2. 절대 클라우드에 올리지 않는 보안 항목 (`.gitignore` 자동 차단)
- `secrets/` (증권사 API 키, 토큰 등 민감 정보)
- `.env`, `*.key`, `*.pem`, `*kis_config*`, `*kis_token*`
- 대용량 캐시(`data/*.parquet`, `.venv/`) → 새 PC에서 자동 재생성됨

## 3. 새 컴퓨터로 바꿨을 때 1분 복구 방법
새 컴퓨터에 Antigravity를 설치한 뒤, 아래 한 문장만 입력하세요:
> **"내 GitHub 저장소 `https://github.com/pasayo12-lab/macro-quant-terminal` 클론해서 파이썬 `.venv` 환경 세팅해 줘"**

또는 터미널에서 직접 실행:
```powershell
git clone https://github.com/pasayo12-lab/macro-quant-terminal.git
cd macro-quant-terminal
uv venv --python 3.12
uv pip install -r requirements.txt
```

## 4. 문제 발생 시 5초 롤백 방법
Antigravity에게 **"v1.3으로 롤백해줘"** (또는 원하는 버전 `v1.0`~`v1.4`)라고 말하거나:
```powershell
git checkout v1.3 -- engine/ api/ docs/ .github/
```
