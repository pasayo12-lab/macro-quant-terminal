# Macro Quant Terminal — Evidence-by-Practice Master Architecture (`v1.0` ~ `v2.2`)

모든 핵심 엔진이 **어떤 최신 학술 논문·실증 근거(Evidence)**에 기반해 설계되었으며, 어떤 함정을 의도적으로 배제했는지 한눈에 정리한 마스터 설계도입니다.

---

## 1. 4계층 하이브리드 아키텍처 & 논문 근거 매핑

| 계층 | 우리 모듈 (`engine/`) | 채택한 학술·실증 근거 (Evidence) | 의도적으로 배제한 함정 (Anti-Patterns) |
|---|---|---|---|
| **Layer 1. 거시 국면 & 인과 논리** | `data_collector.py`, `polymarket_collector.py`, `macro_economist_debate.py` (`v2.2`) | • **Macro Economists in the Machine (`arXiv:2606.08283`, 2026):** 매파/비둘기파 토론을 '편향 교정기'로 활용<br>• **Quantpedia Cross-Asset Regimes:** 금+장기채(`IEF`) 동반 모멘텀 & 구리/금 비율로 4대 체제 판정<br>• **Polymarket Prediction Market:** 실자금 베팅 확률(Skin in the Game) | • **`arXiv:2609.29701` (2026) 경고 반영:** 억지 합의(아첨형 수렴) 금지(`Disagree-or-Commit`), 기술적 차트 리그와 거시 논리를 섞는 '인과 과잉' 차단 |
| **Layer 2. 교차 시장 & 다중 시간축** | `quant_tools.py` (`v1.6`), `ohlcv_scanner.py`, `v6_64yr_macro_ai.py` | • **AQuA (`arXiv:2608.12841`, 2026):** 일봉·스윙 영역에서 인과 전진 분석(Causal Walk-Forward) 샤프 우위 입증<br>• **Mixed-Frequency 분리:** 초단기(5분)·단기(1~5일)·중기(20~60일)·장기(코폭/66년) 독립 계층화 | • 초단타 스캘핑(분·초봉)의 슬리피지·체결 지연 알파 잠식 배제 |
| **Layer 3. 리스크 서킷브레이커 & 자금관리** | `orchestrator.py` (`v1.9`+`v2.2`), `v7_40yr_strategy_battle.py`, 손실 종목 헷징 코치 (`v2.1`) | • **Moreira & Muir (2017) · Harvey et al. (2018):** 변동성 타겟팅(변동성 2선 + 14일 ATR 역가중)으로 MDD 방어<br>• **RMATS (`arXiv:2605.25311`, 2026):** 복합 위기 시 강제 서킷브레이커 + 수렴 검증<br>• **CFR/NBER (2024~2026):** 주식·국채·금 **하락 동반** 상관관계 붕괴(`≥+0.6` & 동반 마이너스) 감지<br>• **M3FT (`arXiv:2611.10586`):** 현물 유지 + 1배 인버스 동적 베타 헷징 | • **쿨다운의 역설(Cooldown Paradox) 배제:** 타이트한 `-3.5%` 손절 + 5일 강제 쿨다운 금지 (V자 반등 영구 놓침 방지)<br>• 상승장 동반 랠리에서의 단순 상관계수 거짓 경보(False Positive) 차단<br>• 2~3배 인버스 ETF 음의 복리 추천 금지 |
| **Layer 4. 자기 채점 & 진화 루프** | `expert_league.py`, `weekly_evolution.py` (`v2.0`), `reflection_memory.py` (`v2.0`) | • **DeepSeek-R1 GRPO + RLVR (2025):** 객관적 실제 주가 보상 + 그룹 상대평가<br>• **NeurIPS 2025 Model Collapse 방지:** KL 발산 고무줄 안전핀 + 다양성 보너스<br>• **SEC (`arXiv:2505.14970`):** 하락·공포장 약점 1.8배 집중 과외<br>• **DGM (`arXiv:2505.22954`):** 4개 아키타입 명예의 전당 아카이브 교배<br>• **FinCon (`arXiv:2407.06567`):** GPU 없는 언어 강화학습(오답 교훈 메모리) | • 미래 데이터 누수(Look-ahead bias) 원천 차단 (`gap=6d` 엄격 전진 분석)<br>• 단일 모델 과적합 및 퇴화 방지 (명예의 전당 기준선 미달 시 승격 기각) |

---

## 2. 패치 버전 이력 & 향후 확장 로드맵
- **완료 (`v1.0` ~ `v2.2`):** 모든 버전 Git Tag 잠금 완료 (5초 롤백 가능, `PATCH_NOTES.md` 참조)
- **향후 실전 확장 (`v3.0` 대기):**
  1. 한국투자증권 모의투자 계좌 실전 연결 (`engine/kis_paper_trader.py` 뼈대 완료)
  2. 실제 체결 로그 기반 슬리피지·수수료 오차 감사기 (`Market Reality Verifier` + `CPCV`)
