// --- v3.9.2 (v3.9-C) Beginner/Pro Explanation Depth & BoK 800 Economic Glossary ---
const DEPTH_STORAGE_KEY = 'qcc_depth_mode_v1';
let currentGlossaryCat = 'all';
let glossaryPopoverTermId = '';

const BOK_GLOSSARY_DATA = [
  // 거시·금리
  { id: 'vix', term: 'VIX (공포지수)', en: 'Volatility Index', cat: '거시·금리', bok: false, easy: '앞으로 한 달간 미국 증시가 얼마나 출렁일지 시장이 느끼는 긴장 온도계입니다.', pro: '20 미만 평온, 20~30 경계, 30+ 변동성 확대, 40+ 과거 투매·극단 공포 구간 참고.' },
  { id: 'vrp', term: 'VRP (공포 프리미엄)', en: 'Variance Risk Premium', cat: '거시·금리', bok: false, easy: '시장에 낀 실제 흔들림 대비 사람들이 보험료를 얼마나 비싸게 쳐주고 있는지 보여줍니다.', pro: 'VIX(내재) − 실현변동성(HV20). 양수가 지나치게 크면 과도한 공포 반영, 음수는 충격 가속 구간.' },
  { id: 'zbt', term: 'ZBT (츠바이크 브레드스)', en: 'Zweig Breadth Thrust', cat: '차트·수급', bok: false, easy: '하락하던 시장에서 오르는 종목 비율이 10일 안에 확 뒤집히는 강력한 출발 신호입니다.', pro: 'NYSE 상승/(상승+하락)의 10일 EMA가 0.40 미만 → 10거래일 내 0.615 이상 돌파 시 발동.' },
  { id: 'term_spread', term: '장단기 금리차', en: 'Yield Curve (10Y-2Y)', cat: '거시·금리', bok: true, easy: '10년짜리 금리에서 2년짜리 금리를 뺀 값으로, 경기 둔화 걱정이 큰지 확인합니다.', pro: '역전(음수) 후 다시 양수로 가파르게 올라오는(불 스티프닝) 구간에서 실제 경기 충격 빈도 주의.' },
  { id: 'hy_oas', term: '하이일드 스프레드', en: 'HY OAS', cat: '거시·금리', bok: true, easy: '신용이 약한 기업들이 돈을 빌릴 때 국채보다 얼마나 더 높은 이자를 내는지 뜻합니다.', pro: '3% 안팎 안정, 4.5%↑ 신용 경계, 6%↑ 시스템 리스크·서킷브레이커 구간 점검.' },
  { id: 'reverse_repo', term: '역레포 (RRP)', en: 'Overnight Reverse Repo', cat: '거시·금리', bok: true, easy: '은행·머니마켓펀드가 남는 현금을 연준에 하루 맡겨두고 받는 안전 금고입니다.', pro: 'RRP 잔액 급감은 시중 유동성 버퍼가 줄어들고 있음을 시사하며 단기금리 변동성을 키움.' },
  { id: 'tapering', term: '테이퍼링', en: 'Tapering', cat: '거시·금리', bok: true, easy: '중앙은행이 시장에 돈을 풀던 수도꼭지를 한꺼번에 잠그지 않고 서서히 줄이는 것입니다.', pro: '실제 긴축(금리인상·QT) 이전 유동성 기대를 꺾어 장기금리와 성장주 밸류에이션에 부담.' },
  { id: 'qt', term: '양적긴축 (QT)', en: 'Quantitative Tightening', cat: '거시·금리', bok: true, easy: '중앙은행이 갖고 있던 채권이 만기 될 때 다시 사지 않고 시중 돈을 회수하는 정책입니다.', pro: '연준 대차대조표 축소 속도와 재무부 일반계정(TGA)·RRP 변화를 합산해 순유동성 체크.' },
  { id: 'qe', term: '양적완화 (QE)', en: 'Quantitative Easing', cat: '거시·금리', bok: true, easy: '금리를 더 내리기 어려울 때 중앙은행이 직접 채권을 사서 돈을 푸는 정책입니다.', pro: '실질금리 하락 및 위험자산 멀티플 확장에 우호적이나 물가 반등 리스크 동반.' },
  { id: 'base_rate', term: '기준금리', en: 'Policy Base Rate', cat: '거시·금리', bok: true, easy: '나라의 모든 예금·대출·채권 이자의 출발점이 되는 중앙은행 대표 금리입니다.', pro: '시장 가격은 현재 금리보다 CME FedWatch의 6~12개월 선행 인하/동결 경로를 선반영.' },
  { id: 'cpi', term: '소비자물가지수 (CPI)', en: 'Consumer Price Index', cat: '거시·금리', bok: true, easy: '우리가 평소 사는 물건·서비스 가격이 작년보다 얼마나 올랐는지 잰 물가 성적표입니다.', pro: '헤드라인보다 주거비·서비스를 포함한 근원(Core) CPI의 MoM 연율 추세가 금리 경로 핵심.' },
  { id: 'pce', term: '개인소비지출 (PCE)', en: 'Personal Consumption Expenditures', cat: '거시·금리', bok: true, easy: '연준이 금리를 정할 때 CPI보다 더 꼼꼼히 보는 공식 물가 지표입니다.', pro: '대체 소비효과를 반영하며, 연준 목표치 2.0% 대비 근원 PCE 추세가 핵심 점검 포인트.' },
  { id: 'nfp', term: '비농업 고용 (NFP)', en: 'Non-Farm Payrolls', cat: '거시·금리', bok: true, easy: '미국에서 농업을 뺀 회사들이 한 달 동안 새로 뽑은 일자리 수입니다.', pro: '헤드라인 수치뿐 아니라 실업률, 시간당 평균임금 상승률, 전월 수정치 3종 동시 확인.' },
  { id: 'stagflation', term: '스태그플레이션', en: 'Stagflation', cat: '거시·금리', bok: true, easy: '경기는 식어서 힘든데 물가만 계속 오르는 가장 까다로운 경제 날씨입니다.', pro: '주식·채권 동반 약세 위험이 커 현금·실물·원자재·달러 방어 비중 점검 구간.' },
  { id: 'dxy', term: '달러 인덱스 (DXY)', en: 'US Dollar Index', cat: '거시·금리', bok: true, easy: '유로·엔화 등 주요 6개 통화 대비 미국 달러의 힘을 한 숫자로 나타냅니다.', pro: '강달러 급등 시 신흥국·원자재·미국 다국적 빅테크 매출 환산에 단기 부담.' },
  { id: 'carry_trade', term: '엔캐리 트레이드', en: 'Yen Carry Trade', cat: '거시·금리', bok: true, easy: '이자가 싼 엔화를 빌려 수익이 높은 미국 주식 등에 투자하는 자금 흐름입니다.', pro: '일본 금리 인상·미일 금리차 축소·USD/JPY 급락 시 글로벌 위험자산 동반 청산 경보.' },
  { id: 'real_rate', term: '실질금리', en: 'Real Interest Rate', cat: '거시·금리', bok: true, easy: '명목 금리에서 물가 상승률을 뺀, 내 돈의 진짜 구매력 이자입니다.', pro: 'TIPS 10년물 상승은 금(Gold)과 고PER 성장주의 할인율 압박 요인으로 작동.' },
  { id: 'soft_landing', term: '연착륙 (소프트랜딩)', en: 'Soft Landing', cat: '거시·금리', bok: true, easy: '물가는 잡으면서도 실업이 크게 늘지 않고 경기가 살며시 내려앉는 이상적 흐름입니다.', pro: '물가 둔화 + 고용 안정 + 기업 EPS 유지 조합이 확인될 때 추세 지속에 유리.' },
  { id: 'nfci', term: '금융환경지수 (NFCI)', en: 'National Financial Conditions Index', cat: '거시·금리', bok: true, easy: '시중에 돈이 잘 돌고 편안한지(음수), 꽉 막혀 빡빡한지(양수) 봅니다.', pro: '시카고 연은 발표. 0 이상 상승 돌파 시 신용·유동성 경색 압력 확인.' },
  { id: 'bok_800', term: '한은 경제금융용어 800선', en: 'BoK Glossary', cat: '거시·금리', bok: true, easy: '한국은행이 일반 국민도 경제를 쉽게 읽도록 정리해 공개한 대표 용어 사전입니다.', pro: '본 터미널 용어사전의 공식 거시 용어 풀이 기준이며, 하단 링크로 원문 전체 검색 가능.' },

  // 차트·수급
  { id: 'ma', term: '이동평균선 (MA)', en: 'Moving Average', cat: '차트·수급', bok: false, easy: '최근 5일·20일·60일·200일 평균 가격을 이어 시장의 큰 물결을 보는 선입니다.', pro: 'MA20 단기 생명선, MA60 수급선, MA200 장기 추세 기준선. 역배열 시 반등 저항 주의.' },
  { id: 'alignment', term: '정배열 / 역배열', en: 'MA Alignment', cat: '차트·수급', bok: false, easy: '짧은 선(5일)이 긴 선(20·60·200일) 위에 차례로 서 있으면 힘이 좋은 정배열입니다.', pro: '정배열 점수 높을수록 추세 지속 확률 우위; 역배열에서 급등은 기술적 반등인지 거래량 확인.' },
  { id: 'rsi', term: 'RSI (상대강도지수)', en: 'Relative Strength Index', cat: '차트·수급', bok: false, easy: '최근 오른 힘과 내린 힘을 0~100점으로 재서 너무 급하게 올랐는지/내렸는지 봅니다.', pro: '30 이하 과매도, 70 이상 단기 과열. 강한 상승장에서는 50~80 밴드 유지 가능.' },
  { id: 'macd', term: 'MACD (추세 오실레이터)', en: 'MACD', cat: '차트·수급', bok: false, easy: '단기와 중기 가격 흐름의 차이를 그려 추세가 붙는지 식는지 확인합니다.', pro: '0선 돌파와 히스토그램 가속/감속(4색) 조합으로 다이버전스 및 모멘텀 약화 점검.' },
  { id: 'bb', term: '볼린저밴드 (20, 2σ)', en: 'Bollinger Bands', cat: '차트·수급', bok: false, easy: '가격이 평소 움직이는 울타리(상·하단)를 만들어 벗어나거나 좁아지는 구간을 봅니다.', pro: '거래량과 결합: 하단+거래량 폭증은 투매, 중심선 지지+저거래량 눌림은 건강한 조정 참고.' },
  { id: 'vpvr', term: 'VPVR · POC (매물대)', en: 'Volume Profile Visible Range', cat: '차트·수급', bok: false, easy: '가격대별로 거래가 가장 많이 터진 자리(POC)를 가로 막대로 보여줍니다.', pro: 'POC는 강력한 자석/지지·저항 역할. 거래량이 얇은 구간(LVN)은 가격이 빠르게 통과.' },
  { id: 'atr', term: 'ATR (평균진폭)', en: 'Average True Range', cat: '차트·수급', bok: false, easy: '한 종목이 하루에 평균적으로 위아래 얼마나 크게 흔들리는지 재는 자입니다.', pro: '손절폭(1.5~2 ATR)과 변동성 정규화 비중 산정의 핵심 기준으로 사용.' },
  { id: 'smart_money', term: '외인·기관 쌍끌이', en: 'Dual Institutional Buying', cat: '차트·수급', bok: false, easy: '외국인과 기관투자자가 같은 날·같은 주에 동시에 주식을 사들이는 힘찬 수급입니다.', pro: '1일 반짝 매수보다 3~5일 연속 순매수 + 거래대금 지속성이 동반될 때 신뢰도 상승.' },
  { id: 'turnover', term: '거래대금', en: 'Trading Value', cat: '차트·수급', bok: false, easy: '단순 주식 수가 아니라 그날 실제로 오간 돈의 총액입니다. 시장의 진짜 관심 크기입니다.', pro: '테마 1차 스캔 시 거래대금 Top 30과 3거래일 지속성으로 단발성 급등을 필터링.' },
  { id: 'rs', term: '상대강도 (RS)', en: 'Relative Strength vs Benchmark', cat: '차트·수급', bok: false, easy: '시장(S&P500)보다 더 잘 버티고 더 많이 오르는지 겨루는 체력 비교 점수입니다.', pro: '지수가 쉬는 날 덜 빠지고 먼저 고점을 돌파하는 선도 섹터·대장주 발굴에 핵심.' },
  { id: 'leader', term: '대장주 / 직접수혜 / 후발주', en: 'Theme Hierarchy', cat: '차트·수급', bok: false, easy: '테마에서 가장 먼저·가장 강하게 달리는 1등이 대장주, 뒤따라오는 종목이 후발주입니다.', pro: '대장주와 후발주 격차가 크게 벌어지면 소외주 추격보다 대장주 지지 확인이 보수적.' },
  { id: 'candle', term: '일봉 캔들 패턴', en: 'Daily Candlestick Pattern', cat: '차트·수급', bok: false, easy: '하루 동안의 시가·고가·저가·종가에 담긴 사는 사람과 파는 사람의 줄다리기 흔적입니다.', pro: '단독 패턴보다 위치(지지/저항·20일선) 및 거래량 배수(1.5x+)와 함께 해석.' },

  // 실적·가치
  { id: 'eps', term: 'EPS (주당순이익)', en: 'Earnings Per Share', cat: '실적·가치', bok: true, easy: '회사가 1년(또는 분기) 동안 번 순이익을 주식 수로 나눈 1주당 성적입니다.', pro: '주가(S&P500) 상승이 멀티플 확장인지 실제 EPS 성장 뒷받침인지 장기 비교 필수.' },
  { id: 'per', term: 'PER (주가수익비율)', en: 'Price-to-Earnings Ratio', cat: '실적·가치', bok: true, easy: '지금 주가가 1년 버는 돈의 몇 배인지 보여줍니다. 낮을수록 이익 대비 싼 편입니다.', pro: '성장률(PEG), 실질금리, 과거 5년 평균 및 동종 업계와 나란히 비교해야 왜곡 방지.' },
  { id: 'pbr', term: 'PBR (주가순자산비율)', en: 'Price-to-Book Ratio', cat: '실적·가치', bok: true, easy: '회사가 가진 순재산(장부가) 대비 주가가 몇 배인지 보여줍니다.', pro: '1 미만이면 청산가치 이하이나, ROE가 낮으면 만성 저평가(밸류트랩) 가능성 점검.' },
  { id: 'roe', term: 'ROE (자기자본이익률)', en: 'Return on Equity', cat: '실적·가치', bok: true, easy: '주주 돈으로 1년 동안 몇 %나 수익을 남겼는지 보여주는 장사 실력입니다.', pro: '부채 레버리지로 부풀려진 ROE인지, 영업이익률·현금흐름이 뒷받침되는지 함께 체크.' },
  { id: 'dcf', term: 'DCF (현금흐름할인법)', en: 'Discounted Cash Flow', cat: '실적·가치', bok: true, easy: '회사가 앞으로 벌 현금을 오늘 가치로 돌려 적정 몸값을 어림하는 계산법입니다.', pro: '성장률·할인율(WACC) 가정 1%p 차이에도 값이 크게 바뀌어 3×3 민감도 표로 확인.' },
  { id: 'wacc', term: 'WACC (가중평균자본비용)', en: 'Weighted Average Cost of Capital', cat: '실적·가치', bok: true, easy: '회사가 사업을 굴리려고 조달한 돈에 대해 매년 감당해야 하는 평균 이자·기대수익 비용입니다.', pro: '금리 상승기엔 WACC 상승으로 먼 미래 현금흐름의 현재가치가 빠르게 할인됨.' },
  { id: 'fcf', term: 'FCF (잉여현금흐름)', en: 'Free Cash Flow', cat: '실적·가치', bok: false, easy: '벌어들인 현금에서 공장·설비 유지비를 빼고 진짜 주머니에 남는 현금입니다.', pro: '배당·자사주 매입·부채 상환의 실탄. 회계상 순이익과 괴리가 크면 이익의 질 의심.' },
  { id: 'guidance', term: '가이던스', en: 'Earnings Guidance', cat: '실적·가치', bok: false, easy: '회사가 직접 "다음 분기·올해는 이 정도 벌 것 같아요"라고 제시하는 예상치입니다.', pro: '이미 지난 실적(Actual) 서프라이즈보다 다음 분기 가이던스 변화가 주가 방향 결정.' },

  // 리스크·전략
  { id: 'vol_drag', term: '변동성 드래그', en: 'Volatility Drag (-0.5·L²·σ²)', cat: '리스크·전략', bok: false, easy: '주가가 올랐다 내렸다 제자리로 흔들릴 때 복리 수익률이 조용히 깎여 나가는 현상입니다.', pro: '현물(1x)도 존재하며 2배(4배 잠식)·3배(9배 잠식) 레버리지는 횡보장 손실 가속.' },
  { id: 'mdd', term: 'MDD (최대낙폭)', en: 'Maximum Drawdown', cat: '리스크·전략', bok: false, easy: '가장 높았던 꼭대기에서 가장 깊었던 바닥까지 계좌가 얼마나 빠졌는지 보여줍니다.', pro: '-50% 하락 후 원금 복구에는 +100% 상승이 필요. 전략 평가 시 수익률과 반드시 병렬 확인.' },
  { id: 'ulcer', term: 'Martin / Ulcer Index', en: 'Pain-Adjusted Return', cat: '리스크·전략', bok: false, easy: '얼마나 깊고 오래 물려 있었는지(마음고생)까지 고려해 수익의 질을 매기는 점수입니다.', pro: '40년 전략 배틀 v2 핵심 지표. 높은 수익률보다 낮고 짧은 낙폭 구간을 높게 평가.' },
  { id: 'rr', term: '손익비 (1:2 RR)', en: 'Risk-Reward Ratio', cat: '리스크·전략', bok: false, easy: '틀렸을 때 잃는 폭(1)보다 맞았을 때 노리는 폭(2)이 몇 배인지 따지는 약속입니다.', pro: '1:2 손익비 기준 이론상 손익분기 승률은 33.3% (+ 수수료·슬리피지 감안 필요).' },
  { id: 'rebalancing', term: '리밸런싱', en: 'Portfolio Rebalancing', cat: '리스크·전략', bok: true, easy: '많이 오른 자산은 조금 덜어내고 덜 오른 자산을 채워 처음 정한 비율로 맞추는 것입니다.', pro: '변동성 구간에서 자동적인 고점 축소·저점 보충 효과(바벨 전략의 핵심 규율).' },
  { id: 'hhi', term: 'HHI (집중도 지수)', en: 'Herfindahl-Hirschman Index', cat: '리스크·전략', bok: true, easy: '내 계좌가 한 종목·한 업종에 얼마나 쏠려 있는지 숫자로 재는 편식 점수입니다.', pro: '높을수록 단일 이벤트 충격에 취약. 2,500+ 고집중 구간은 비중 분산 점검 참고.' },
  { id: 'slippage', term: '슬리피지', en: 'Slippage', cat: '리스크·전략', bok: false, easy: '내가 생각한 가격과 실제로 체결된 가격 사이에 생기는 작은 틈(비용)입니다.', pro: '거래량이 얇은 종목·장초반 변동성 구간에서 확대. 실전 백테스트 시 반드시 차감.' },
  { id: 'noise_gate', term: '노이즈게이트', en: 'Noise Gate Verification', cat: '리스크·전략', bok: false, easy: '소문·과장된 제목을 걸러내고 공식 숫자와 맞는지 먼저 확인해 주는 거름망입니다.', pro: '🟢 공식 근거 / 🟡 시장 기대 / 🔴 미확인 루머 3단계로 분류해 감정적 추격을 방지.' },
];

const GLOSSARY_QA_ITEMS = [
  { q: 'VIX가 30을 넘으면 무조건 위험한 건가요?', a: '단기 흔들림이 커진 "비가 많이 오는 날씨"라는 뜻입니다. 다만 과거 데이터상 VIX가 급등하고 VIX/VIX3M 비율이 1.0을 넘는 극단적 공포 구간은 하락이 끝자락에 가까웠던 경우도 많았습니다. 한 번에 움직이기보다 분할 관찰과 현금 여력 점검이 먼저입니다.' },
  { q: '1배 현물 종목에도 "변동성 드래그"가 생기나요?', a: '네, 생깁니다. 예: 100원이 +20% 오르면 120원이 되고, 다음 날 -20% 내리면 96원이 됩니다. 레버리지(2x·3x)는 그 잠식이 4배·9배로 훨씬 빨라질 뿐, 현물(1x)도 추세 없이 위아래 흔들리기만 하면 복리 효율이 떨어집니다.' },
  { q: '외국인·기관 "쌍끌이"가 나오면 바로 믿어도 되나요?', a: '하루짜리 쌍끌이는 선물·지수 편입 등 일시적 이벤트일 수 있습니다. 테마 보드의 "3거래일 지속성"과 거래대금 Top 30 여부를 함께 보고, 추세가 이어지는지 확인하는 게 훨씬 안전합니다.' },
  { q: 'ZBT(0.40 → 0.615)는 왜 중요한가요?', a: '바닥권 공포가 끝날 때 대형주 몇 개가 아니라 시장 전체 종목이 한꺼번에 살아나는지 확인하는 공식 거래소 지표입니다. 1943~2025년 20회 발동 사례에서는 중장기 상승 전환 확률이 높았지만, 100% 보장은 아니므로 참고 지표로 씁니다.' },
  { q: '하이일드 스프레드가 올라가면 주식과 무슨 상관인가요?', a: '신용이 약한 기업들의 이자 부담이 커진다는 뜻입니다. 기업 부도 우려가 번지면 주식 시장도 함께 흔들릴 가능성이 높아, 본 터미널에서는 서킷브레이커 체크 항목 중 하나로 감시합니다.' },
  { q: 'DCF 적정주가는 왜 정답이 아닌가요?', a: 'DCF는 "앞으로 몇 % 성장할지(가정)"와 "할인율(WACC)"에 따라 값이 크게 달라집니다. 그래서 본 터미널은 사실(현재 가격·매출)과 가정을 분리해 보여주고, 3×3 민감도 표로 최악·기본·낙관 범위를 함께 보도록 설계했습니다.' },
  { q: '입문 모드와 실전 모드는 데이터가 다른가요?', a: '아니요, 100% 같은 공식 데이터입니다. "입문"은 1줄 쉬운 요약과 용어 가이드를 먼저 펼쳐 부담을 줄여주고, "실전"은 설명 배너를 접고 수치·손익비·상대강도 중심으로 간결하게 보여줍니다.' },
  { q: '노이즈게이트의 "🔴 미확인 루머"는 무조건 가짜인가요?', a: '아닙니다. "관계자에 따르면", "가능성" 같은 추측성 표현이나 거래액이 얇은 베팅처럼 아직 공식 숫자·공시로 확인되지 않았다는 뜻입니다. 진짜 뉴스로 확정되기 전에는 VIX·200일선 같은 실제 가격 반응을 확인하라는 주의 표시입니다.' },
];

function getDepthMode() {
  try {
    const saved = localStorage.getItem(DEPTH_STORAGE_KEY);
    return saved === 'pro' ? 'pro' : 'beginner';
  } catch (e) {
    return 'beginner';
  }
}

function applyDepthMode(mode) {
  const m = mode === 'pro' ? 'pro' : 'beginner';
  document.body.classList.toggle('depth-beginner', m === 'beginner');
  document.body.classList.toggle('depth-pro', m === 'pro');
  const btn = document.getElementById('depthModeBtn');
  if (btn) {
    btn.innerHTML = m === 'pro'
      ? '<span class="btn-lbl-long">⚡ 실전</span><span class="btn-lbl-short">⚡실전</span>'
      : '<span class="btn-lbl-long">🌱 입문</span><span class="btn-lbl-short">🌱입문</span>';
    btn.title = m === 'pro'
      ? '현재: 실전 모드 (원시 지표·수치 집중) — 클릭 시 입문 모드로 전환'
      : '현재: 입문 모드 (쉬운 1줄 풀이·용어 가이드 표시) — 클릭 시 실전 모드로 전환';
  }
  const inlineLbl = document.getElementById('depthInlineLabel');
  if (inlineLbl) {
    inlineLbl.innerHTML = m === 'pro'
      ? '⚡ <b>실전 모드:</b> 원시 지표·수치 집중 화면 (데이터는 입문 모드와 100% 동일)'
      : '🌱 <b>입문 가이드:</b> 궁금한 용어는 눌러보세요 (데이터는 실전 모드와 100% 동일)';
  }
  const inlineBtn = document.getElementById('depthInlineSwitchBtn');
  if (inlineBtn) {
    inlineBtn.textContent = m === 'pro' ? '🌱 입문 모드로 돌아가기' : '⚡ 실전 모드로 전환';
  }
  if (typeof themeFlowData !== 'undefined' && themeFlowData && typeof renderThemeMoneyFlow === 'function') {
    renderThemeMoneyFlow(themeFlowData);
  }
}

function toggleDepthMode() {
  const next = getDepthMode() === 'pro' ? 'beginner' : 'pro';
  try { localStorage.setItem(DEPTH_STORAGE_KEY, next); } catch (e) {}
  applyDepthMode(next);
}

function renderGlossaryChip(termId, displayLabel) {
  const item = BOK_GLOSSARY_DATA.find((x) => x.id === termId);
  if (!item) return escapeHtml(displayLabel || termId);
  const lbl = escapeHtml(displayLabel || item.term);
  return `<button type="button" class="gloss-term" onclick="showGlossaryPopover('${item.id}', this)" title="${escapeHtml(item.easy)}">${lbl}</button>`;
}

function showGlossaryPopover(termId, anchorEl) {
  const pop = document.getElementById('glossaryPopover');
  const item = BOK_GLOSSARY_DATA.find((x) => x.id === termId);
  if (!pop || !item) return;

  if (glossaryPopoverTermId === termId && pop.style.display === 'block') {
    closeGlossaryPopover();
    return;
  }
  glossaryPopoverTermId = termId;

  const isPro = getDepthMode() === 'pro';
  const bokBadge = item.bok ? '<span class="pill" style="font-size:10px;padding:1px 6px;">한은 800선</span>' : '<span class="pill" style="font-size:10px;padding:1px 6px;">퀀트 핵심</span>';
  pop.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:5px;">
      <b style="font-size:13px;color:var(--text);">${escapeHtml(item.term)}</b>
      <div style="display:flex;align-items:center;gap:4px;">${bokBadge}<button type="button" class="tv-icon-btn" style="height:20px;padding:0 6px;font-size:10.5px;" onclick="closeGlossaryPopover()">✕</button></div>
    </div>
    <div style="font-size:12.4px;color:var(--text-2);line-height:1.5;margin-bottom:6px;">${escapeHtml(item.easy)}</div>
    <div style="font-size:11.6px;color:var(--text-3);background:var(--surface-2);border:1px solid var(--border);border-radius:7px;padding:6px 8px;line-height:1.45;">
      <b style="color:${isPro ? 'var(--primary)' : 'var(--text-2)'};">⚡ 실전 기준:</b> ${escapeHtml(item.pro)}
    </div>
    <div style="display:flex;justify-content:flex-end;margin-top:6px;">
      <button type="button" class="radar-fbtn" onclick="closeGlossaryPopover();toggleGlossaryModal(true, '${escapeHtml(item.term.split(' ')[0])}')">📖 용어사전 전체보기 ↗</button>
    </div>
  `;
  pop.style.display = 'block';

  if (anchorEl && typeof anchorEl.getBoundingClientRect === 'function') {
    const rect = anchorEl.getBoundingClientRect();
    const popW = Math.min(340, window.innerWidth - 24);
    pop.style.width = popW + 'px';
    const left = Math.max(12, Math.min(window.innerWidth - popW - 12, rect.left));
    const spaceBelow = window.innerHeight - rect.bottom;
    const top = spaceBelow > 190 ? rect.bottom + 6 : Math.max(12, rect.top - 175);
    pop.style.left = left + 'px';
    pop.style.top = top + 'px';
  }
}

function closeGlossaryPopover() {
  const pop = document.getElementById('glossaryPopover');
  if (pop) pop.style.display = 'none';
  glossaryPopoverTermId = '';
}

function setGlossaryCat(cat) {
  currentGlossaryCat = cat || 'all';
  document.querySelectorAll('#glossaryCatBtns .radar-fbtn').forEach((b) => {
    b.classList.toggle('active', b.dataset.gcat === currentGlossaryCat);
  });
  renderGlossaryList();
}

function renderGlossaryList() {
  const listEl = document.getElementById('glossaryList');
  const qaEl = document.getElementById('glossaryQaBox');
  const inp = document.getElementById('glossarySearchInp');
  if (!listEl) return;

  const q = String(inp ? inp.value : '').trim().toLowerCase();
  const filtered = BOK_GLOSSARY_DATA.filter((it) => {
    if (currentGlossaryCat !== 'all' && it.cat !== currentGlossaryCat) return false;
    if (!q) return true;
    return [it.term, it.en, it.cat, it.easy, it.pro].some((s) => String(s || '').toLowerCase().includes(q));
  });

  if (!filtered.length) {
    listEl.innerHTML = '<div class="subcard muted" style="text-align:center;">일치하는 용어가 없습니다. 다른 키워드(예: VIX, 금리, EPS, 드래그)로 검색해 보세요.</div>';
  } else {
    listEl.innerHTML = filtered.map((it) => `
      <div class="glossary-item">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:4px;">
          <b style="font-size:13.2px;color:var(--text);">${escapeHtml(it.term)} <span class="muted" style="font-size:11px;font-weight:500;">${escapeHtml(it.en)}</span></b>
          <div style="display:flex;gap:4px;">
            <span class="pill" style="font-size:10px;padding:1px 6px;">${escapeHtml(it.cat)}</span>
            ${it.bok ? '<span class="tag-up" style="font-size:10px;">한은 800선</span>' : ''}
          </div>
        </div>
        <div style="font-size:12.4px;color:var(--text-2);line-height:1.5;">🌱 ${escapeHtml(it.easy)}</div>
        <div class="muted" style="font-size:11.6px;line-height:1.45;margin-top:3px;">⚡ <b>실전 기준:</b> ${escapeHtml(it.pro)}</div>
      </div>
    `).join('');
  }

  if (qaEl) {
    const qaFiltered = q
      ? GLOSSARY_QA_ITEMS.filter((x) => (x.q + x.a).toLowerCase().includes(q))
      : GLOSSARY_QA_ITEMS;
    qaEl.innerHTML = qaFiltered.map((x) => `
      <details class="glossary-qa-item">
        <summary>${escapeHtml(x.q)}</summary>
        <div class="glossary-qa-body">${escapeHtml(x.a)}</div>
      </details>
    `).join('') || '<div class="muted" style="font-size:12px;">검색어와 일치하는 Q&amp;A가 없습니다.</div>';
  }
}

function toggleGlossaryModal(open, initialQuery = '') {
  const modal = document.getElementById('glossaryModal');
  if (!modal) return;
  modal.classList.toggle('open', Boolean(open));
  if (open) {
    closeGlossaryPopover();
    const inp = document.getElementById('glossarySearchInp');
    if (inp) {
      inp.value = String(initialQuery || '');
      setTimeout(() => inp.focus(), 60);
    }
    setGlossaryCat('all');
  }
}

function initGlossaryAndDepth() {
  applyDepthMode(getDepthMode());
  document.addEventListener('click', (e) => {
    const pop = document.getElementById('glossaryPopover');
    if (!pop || pop.style.display !== 'block') return;
    if (pop.contains(e.target) || (e.target && e.target.closest && e.target.closest('.gloss-term'))) return;
    closeGlossaryPopover();
  });
}
