// --- v3.9.2 (v3.9-C) Beginner/Pro Explanation Depth & BoK 800 Economic Glossary ---
const DEPTH_STORAGE_KEY = 'qcc_depth_mode_v1';
const FIRST_VISIT_GUIDE_KEY = 'qcc_first_visit_guide_dismissed_v1';
let currentGlossaryCat = 'all';
let glossaryPopoverTermId = '';

// v5.6.0: Beginner card guides (strict 3-line formula: what / how to read / what to check; zero buy/sell directives)
const BEGINNER_CARD_GUIDES = [
  {
    id: 'orchHeroCard',
    defaultOpen: true,
    oneLine: '오늘 미국 증시 날씨와 현금을 얼마나 쥐고 있을지 3초 만에 확인하는 출발점입니다.',
    what: '여러 거시·시장 지표를 하나로 묶어 오늘 장의 온도(좋음·눈치보기·주의)와 참고 위험 비중을 요약한 카드입니다.',
    read: '참고 비중이 20%라면 나머지 80%는 현금으로 두고 천천히 보라는 뜻이며, 경고 개수가 늘수록 변동성 주의 구간입니다.',
    check: '오늘의 판단 문구, 참고 비중(%), 그리고 하단 VIX·미국 10년물 금리·다음 주요 일정을 먼저 확인하세요.',
  },
  {
    id: 'morningScanPreviewCard',
    oneLine: '어젯밤 거래량이 튀거나 가격이 크게 흔들린 미국 주요 종목 TOP 3를 모아둡니다.',
    what: '26개 대표 종목·ETF 중 평소보다 거래량이 몰리거나 낙폭·변동성이 커진 종목을 장 마감 후 자동 추린 목록입니다.',
    read: '거래량 배수(Vol)가 높을수록 시장 관심이 쏠렸다는 뜻이고, 3축 합의는 추세·가격 위치·손익비 3조건 충족 개수입니다.',
    check: '관심 있는 종목 이름을 눌러 차트 탭으로 이동해 전체 흐름을 확인해 보세요.',
  },
  {
    id: 'noiseGateCard',
    oneLine: '뉴스와 SNS 소문을 공식 지표와 대조해 믿을 만한 정보인지 먼저 걸러주는 거름망입니다.',
    what: '공식 통계·언론 뉴스·커뮤니티 화제를 모아 공식 근거 / 시장 기대 / 미확인 주의 3단계로 분류한 피드입니다.',
    read: '빨간색(주의)은 아직 확인되지 않은 소문·SNS 화제이며, 브리핑의 참고 비중 계산에는 0%만 반영됩니다.',
    check: '자극적인 제목에 흔들리기 전에 옆에 붙은 등급 배지와 출처를 먼저 확인하는 습관을 들여보세요.',
  },
  {
    id: 'themeFlowCard',
    oneLine: '오늘 주식 시장에서 돈이 어느 업종·테마로 몰리고 있는지 한눈에 보는 자금 지도입니다.',
    what: '한국과 미국 시장의 주요 테마별 거래대금, 상승 종목 수, 최근 3일 지속성을 정리한 수급 보드입니다.',
    read: '테마 강도 점수가 높고 3일 연속 강세가 이어질수록 단발성 반짝이 아닌 자금 유입 흐름으로 읽습니다.',
    check: '상단 한국/미국 버튼으로 원하는 시장을 고르고, 대장주 칩을 눌러 차트에서 위치를 확인해 보세요.',
  },
  {
    id: 'tvChartCard',
    oneLine: '개별 종목의 주가 흐름, 지지·저항선, AI 자리 해설을 함께 보는 메인 차트입니다.',
    what: '일봉·주봉·월봉 캔들과 이동평균선·거래량·보조지표를 한 화면에서 확인하고 AI 스윙 브리핑을 받는 공간입니다.',
    read: '이동평균선이 아래에서 위로 나란히 서면(정배열) 힘이 좋은 흐름, 역배열이면 반등 저항을 점검하는 구간입니다.',
    check: '종목을 검색한 뒤 클린 스윙 버튼이나 AI 스윙 멘토링으로 현재 자리의 핵심 근거만 깔끔하게 확인하세요.',
  },
  {
    id: 'pfXrayCard',
    oneLine: '내 계좌가 특정 종목이나 섹터에 너무 쏠려 있지 않은지 건강검진해 주는 카드입니다.',
    what: '보유 종목을 입력하거나 스샷·CSV로 불러오면 업종 편중(HHI), 현금 비중, 하락 시나리오 영향을 점검합니다.',
    read: '한 종목·한 업종 비중이 과도하면 시장 충격 시 계좌 흔들림이 커집니다. 오늘 브리핑 참고 비중과 나란히 비교해 보세요.',
    check: '상단 브리핑 비중 대조 1줄과 현금·충격 슬라이더로 내 계좌의 버팀력을 확인해 보세요.',
  },
  {
    id: 'pfHoldingsCard',
    oneLine: '내가 들고 있는 종목들의 관련 뉴스와 과거 매매 복기를 한곳에 모아둡니다.',
    what: '내 계좌에 등록한 종목과 연결된 최근 뉴스 요약과 스냅샷 변화(추가·축소 내역)를 정리하는 공간입니다.',
    read: '뉴스 제목 옆 영향 표시와 과거 매수 근거(thesis)가 아직 유효한지 차분히 대조해 읽습니다.',
    check: '보유 종목 중 큰 뉴스가 뜬 종목이 있는지 확인하고, 필요 시 손실 헷징·리밸런싱 탭으로 이동하세요.',
  },
  {
    id: 'macroCalCard',
    oneLine: '금리 결정(FOMC), 물가(CPI), 고용(NFP) 등 시장이 크게 흔들리는 공식 발표 일정표입니다.',
    what: '미국 연준·노동부·상무부 공식 경제 지표 발표일과 주요 빅테크 실적 일정을 다가오는 순서대로 보여줍니다.',
    read: 'D-Day가 가까울수록 발표 직전·직후 주가 변동성이 커지기 쉬우므로 무리한 추격을 피하는 기준표로 씁니다.',
    check: '가장 가까운 일정의 발표 시각(한국 시간)과 이전 치·예상 치를 미리 체크해 두세요.',
  },
  {
    id: 'macro4AxisCard',
    oneLine: '미국 경제의 4가지 기둥(성장·경기·물가·고용)이 지금 건강한지 2×2로 보는 성적표입니다.',
    what: '미국 공식 통계(BEA·BLS·연준)를 성장·경기·물가·고용 4축으로 묶어 큰 경기 흐름을 확인하는 카드입니다.',
    read: '물가가 안정되면서 성장·고용이 버티면 우호적(연착륙), 물가가 다시 뛰거나 고용이 급랭하면 경계 구간입니다.',
    check: '4개 축 중 빨간 경고등이 켜진 축이 있는지 먼저 훑어보세요.',
  },
  {
    id: 'spxEpsCard',
    oneLine: '미국 주가(S&P 500)가 기업이 실제로 버는 돈(EPS)에 비해 비싼지 싼지 장기 비교합니다.',
    what: '주가지수 상승이 진짜 기업 이익 성장 덕분인지, 아니면 기대감(PER)만 부풀었는지 장기 그래프로 보여줍니다.',
    read: '주가 선이 이익(EPS) 선보다 너무 가파르게 앞서 나가면 밸류에이션(멀티플) 과열 경계 구간으로 읽습니다.',
    check: '현재 PER 배수와 과열/적정 배지를 보고 중장기 기대수익 눈높이를 조절하는 참고 자료로 쓰세요.',
  },
  {
    id: 'yenCarryCard',
    oneLine: '싼 엔화를 빌려 미국 주식에 들어온 자금이 빠져나갈 위험이 있는지 보는 경보등입니다.',
    what: '엔/달러 환율, 미국-일본 국채 금리차, VIX를 합쳐 엔캐리 청산 압력을 0~100점으로 나타냅니다.',
    read: '점수가 낮으면(초록) 안정 구간, 엔화 급등과 함께 점수가 높아지면 글로벌 증시 단기 흔들림 주의 구간입니다.',
    check: '환율 급변 뉴스가 나올 때 진짜 청산 압력이 커졌는지 숫자로 확인하는 용도로 활용하세요.',
  },
  {
    id: 'byFingerCard',
    oneLine: '13개 AI·정량 모델이 실제 수수료까지 떼고 누가 진짜 잘 맞추는지 성적표를 매깁니다.',
    what: '각 전략·AI 모델의 모의 채점 성적, 마찰 비용(수수료·슬리피지) 반영 결과, 주간 과적합 검증 상태를 보여줍니다.',
    read: '단순 수익률보다 마찰 비용을 뺀 순성과와 표본 일수(20일 이상 정식 반영)가 충분한지 함께 읽습니다.',
    check: '현재 어떤 모델이 1위인지, 브리핑 발언권 비중이 어떻게 배분됐는지 투명하게 확인해 보세요.',
  },
];

const BEGINNER_HEADING_GUIDES = [
  {
    match: '한줄 시황',
    oneLine: '간밤 미국 증시에서 무슨 일이 있었는지 출근길에 10초 만에 읽는 요약입니다.',
    what: '지수 등락과 핵심 이슈를 전문 용어 없이 한 문장·핵심 포인트로 압축한 데일리 시황 카드입니다.',
    read: '지수 방향과 함께 채권 금리·달러·VIX가 같은 방향인지 엇갈리는지 함께 읽으면 시장 분위기가 잡힙니다.',
    check: '오늘 장을 움직인 가장 큰 이유 1가지만 기억해 두고 다음 카드로 넘어가세요.',
  },
  {
    match: 'AI 전문가 대표 판정',
    oneLine: '최근 1년 성적이 가장 좋았던 AI 모델들이 보는 단기(5~20일) 상승·조정 확률입니다.',
    what: '매일 채점 리그의 상위 모델 판정과 66년 역사 확률을 나란히 보여주는 근거 카드입니다.',
    read: '55% 이상이면 상승 쪽 우세, 45~55%는 방향성이 팽팽한 중립(눈치보기) 구간으로 읽습니다.',
    check: '단기(5일)와 중기(20일) 확률이 같은 방향인지 엇갈리는지 확인해 보세요.',
  },
  {
    match: '폴리마켓',
    oneLine: '전 세계 사람들이 실제 돈을 걸고 예측한 금리·경기·이슈 확률을 보여줍니다.',
    what: '글로벌 예측 시장(Polymarket)에서 실제 거래 대금이 유입된 주요 거시 이벤트의 실시간 확률입니다.',
    read: '뉴스 의견보다 실제 자금이 걸린 시장 기대치를 보되, 24시간 거래액이 얇은 베팅은 과민 해석을 피합니다.',
    check: '연준 금리 인하/동결 등 핵심 거시 이벤트의 시장 컨센서스가 어제보다 크게 바뀌었는지 확인하세요.',
  },
];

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
      ? '<span class="btn-lbl-long">실전</span><span class="btn-lbl-short">실전</span>'
      : '<span class="btn-lbl-long">입문</span><span class="btn-lbl-short">입문</span>';
    btn.title = m === 'pro'
      ? '현재: 실전 모드 (원시 지표·수치 집중) — 클릭 시 입문 모드로 전환'
      : '현재: 입문 모드 (쉬운 1줄 풀이·용어 가이드 표시) — 클릭 시 실전 모드로 전환';
  }
  const inlineLbl = document.getElementById('depthInlineLabel');
  if (inlineLbl) {
    inlineLbl.innerHTML = m === 'pro'
      ? '<b>실전 모드:</b> 원시 지표·수치 집중 화면 (데이터는 입문 모드와 동일)'
      : '<b>입문 가이드:</b> 궁금한 용어를 눌러 확인하세요 (데이터는 실전 모드와 동일)';
  }
  const inlineBtn = document.getElementById('depthInlineSwitchBtn');
  if (inlineBtn) {
    inlineBtn.textContent = m === 'pro' ? '입문 모드로 돌아가기' : '실전 모드로 전환';
  }
  if (typeof themeFlowData !== 'undefined' && themeFlowData && typeof renderThemeMoneyFlow === 'function') {
    renderThemeMoneyFlow(themeFlowData);
  }
  syncFirstVisitGuideVisibility();
}

function syncFirstVisitGuideVisibility() {
  const bar = document.getElementById('firstVisitGuideBar');
  if (!bar) return;
  let dismissed = false;
  try { dismissed = localStorage.getItem(FIRST_VISIT_GUIDE_KEY) === '1'; } catch (e) {}
  bar.style.display = (dismissed || getDepthMode() === 'pro') ? 'none' : 'flex';
}

function dismissFirstVisitGuide() {
  try { localStorage.setItem(FIRST_VISIT_GUIDE_KEY, '1'); } catch (e) {}
  const bar = document.getElementById('firstVisitGuideBar');
  if (bar) bar.style.display = 'none';
}

function _getLiveHeroExampleLine() {
  try {
    const ctx = (typeof BRAIN_CTX !== 'undefined' && BRAIN_CTX) ? BRAIN_CTX : {};
    const adjRaw = (ctx.adj_deploy_pct != null)
      ? ctx.adj_deploy_pct
      : ((typeof ORCH_ADJ_PCT !== 'undefined' && ORCH_ADJ_PCT != null) ? ORCH_ADJ_PCT : null);
    const adj = (adjRaw != null) ? Number(adjRaw) : null;
    let vix = (ctx.vix_now != null) ? Number(ctx.vix_now) : null;
    if (vix == null || Number.isNaN(vix)) {
      const vEl = document.getElementById('heroKpiVix');
      const m = vEl ? String(vEl.textContent || '').match(/\d+(?:\.\d+)?/) : null;
      if (m) vix = Number(m[0]);
    }
    if (adj != null && !Number.isNaN(adj)) {
      const cash = Math.max(0, Math.round(100 - adj));
      const vixTxt = (vix != null && !Number.isNaN(vix)) ? ` · 현재 공포지수(VIX) ${vix.toFixed(2)}` : '';
      return `오늘 숫자 예시: 참고 비중 ${Math.round(adj)}% = 현금 약 ${cash}%를 쥐고 흐름을 확인하는 날${vixTxt}`;
    }
  } catch (e) {}
  return '오늘 숫자 예시: 참고 비중이 낮을수록 현금을 넉넉히 두고 천천히 흐름을 살피는 구간입니다.';
}

function _buildBeginnerGuideEl(g, extraLiveLine) {
  const det = document.createElement('details');
  det.className = 'beg-card-guide';
  if (g.defaultOpen) det.open = true;
  const liveHtml = extraLiveLine
    ? `<div style="margin-top:3px;color:var(--primary);font-weight:600;">• ${escapeHtml(extraLiveLine)}</div>`
    : '';
  det.innerHTML = `
    <summary>
      <span class="beg-guide-one">${escapeHtml(g.oneLine)}</span>
      <span class="beg-guide-pill">쉽게 읽기 ▾</span>
    </summary>
    <div class="beg-guide-body">
      <div><b>1. 이게 뭔가요:</b> ${escapeHtml(g.what)}</div>
      <div><b>2. 어떻게 읽나요:</b> ${escapeHtml(g.read)}</div>
      <div><b>3. 뭘 보면 되나요:</b> ${escapeHtml(g.check)}</div>
      ${liveHtml}
    </div>
  `;
  return det;
}

function injectBeginnerCardGuides() {
  const liveLine = _getLiveHeroExampleLine();
  // 1) Inject by exact card ID
  BEGINNER_CARD_GUIDES.forEach((g) => {
    const card = document.getElementById(g.id);
    if (!card || card.querySelector('.beg-card-guide')) return;
    const anchor = card.querySelector('.card-hdr, h2, .orch-top-bar');
    const el = _buildBeginnerGuideEl(g, g.id === 'orchHeroCard' ? liveLine : '');
    if (anchor && anchor.parentNode === card) {
      anchor.insertAdjacentElement('afterend', el);
    } else {
      card.insertBefore(el, card.firstChild);
    }
  });
  // 2) Inject by heading text for cards without fixed IDs
  document.querySelectorAll('.card').forEach((card) => {
    if (card.querySelector('.beg-card-guide')) return;
    const h2 = card.querySelector('h2');
    if (!h2) return;
    const txt = String(h2.textContent || '');
    const matched = BEGINNER_HEADING_GUIDES.find((g) => txt.includes(g.match));
    if (!matched) return;
    const anchor = card.querySelector('.card-hdr') || h2;
    const el = _buildBeginnerGuideEl(matched, '');
    if (anchor && anchor.parentNode === card) {
      anchor.insertAdjacentElement('afterend', el);
    } else {
      card.insertBefore(el, card.firstChild);
    }
  });
}

function toggleManualModal(open) {
  const modal = document.getElementById('manualModal');
  if (!modal) return;
  modal.classList.toggle('open', Boolean(open));
  if (!open) return;
  closeGlossaryPopover();
  const body = document.getElementById('manualModalBody');
  if (!body) return;
  const liveLine = _getLiveHeroExampleLine();
  body.innerHTML = `
    <div class="manual-ch">
      <div class="manual-ch-title">1장. 아침 3분, 터미널 보는 순서</div>
      <div style="font-size:12.3px;line-height:1.65;color:var(--text-2);">
        <div><b>① 브리핑 탭 (30초):</b> 오늘 시장 날씨(좋음·눈치보기·주의)와 참고 비중을 확인해 전체 분위기부터 잡습니다.</div>
        <div><b>② 테마수급 탭 (30초):</b> 오늘 한국·미국 시장에서 돈이 어느 업종으로 몰리는지 확인합니다.</div>
        <div><b>③ 차트 탭 (1분):</b> 관심 있는 종목을 검색해 이동평균선 흐름과 AI 자리 브리핑을 읽어봅니다.</div>
        <div><b>④ 내계좌 탭 (1분):</b> 내 보유 비중이 한쪽으로 쏠리지 않았는지 X-Ray와 리밸런싱 계산기로 점검합니다.</div>
      </div>
      <div class="manual-live-box">${escapeHtml(liveLine)}</div>
    </div>
    <div class="manual-ch">
      <div class="manual-ch-title">2장. 경제·투자 초보 필수 5개념 <span class="muted" style="font-weight:500;font-size:11px;">(누르면 용어사전 상세 풀이)</span></div>
      <div class="manual-concept-grid">
        <div class="manual-concept-item"><b>기준금리 · 국채금리</b><br>돈의 가격입니다. 금리가 오르면 주식에 부담, 내려가면 숨통이 트입니다. <button type="button" class="fvg-link" style="font-size:11px;" onclick="toggleManualModal(false);toggleGlossaryModal(true,'기준금리')">자세히 →</button></div>
        <div class="manual-concept-item"><b>물가 (CPI · PCE)</b><br>생활 물가가 너무 빠르게 오르면 중앙은행이 금리를 내리기 어려워집니다. <button type="button" class="fvg-link" style="font-size:11px;" onclick="toggleManualModal(false);toggleGlossaryModal(true,'CPI')">자세히 →</button></div>
        <div class="manual-concept-item"><b>공포지수 (VIX)</b><br>미국 증시의 긴장 온도계입니다. 20↓ 평온 · 30↑ 흔들림 주의 구간입니다. <button type="button" class="fvg-link" style="font-size:11px;" onclick="toggleManualModal(false);toggleGlossaryModal(true,'VIX')">자세히 →</button></div>
        <div class="manual-concept-item"><b>이동평균선 (MA)</b><br>최근 5·20·60·200일 평균 가격을 이은 선으로 주가의 큰 물결을 봅니다. <button type="button" class="fvg-link" style="font-size:11px;" onclick="toggleManualModal(false);toggleGlossaryModal(true,'이동평균선')">자세히 →</button></div>
        <div class="manual-concept-item"><b>손익비 (1:2 RR)</b><br>틀렸을 때 감수할 폭(1)보다 맞았을 때 기대 폭(2)이 2배 이상인지 따집니다. <button type="button" class="fvg-link" style="font-size:11px;" onclick="toggleManualModal(false);toggleGlossaryModal(true,'손익비')">자세히 →</button></div>
      </div>
      <div style="margin-top:8px;display:flex;justify-content:flex-end;">
        <button type="button" class="radar-fbtn" style="padding:4px 10px;font-size:11.5px;" onclick="toggleManualModal(false);toggleGlossaryModal(true,'')">한은 경제금융용어 800선 핵심 사전 전체 열기 →</button>
      </div>
    </div>
    <div class="manual-ch" style="margin-bottom:0;">
      <div class="manual-ch-title">3장. 안심하고 쓰는 법 (이 터미널이 하지 않는 것)</div>
      <div style="font-size:12.2px;line-height:1.6;color:var(--text-2);">
        • <b>종목 추천·매매 대행 없음:</b> "사라/팔아라" 지시가 아니라 현재 날씨와 자리를 읽는 참고 도구입니다.<br>
        • <b>비밀번호 요구 없음:</b> 은행·증권사 로그인 정보를 절대 수집하지 않으며, 업로드한 캡처·CSV는 즉시 폐기됩니다.<br>
        • <b>입문 ↔ 실전 전환:</b> 익숙해지면 상단 <b>[입문]</b> 버튼을 눌러 카드 설명을 숨기고 수치 집중 화면으로 쓸 수 있습니다.
      </div>
    </div>
  `;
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

function showOrigPopover(btnEl) {
  const pop = document.getElementById('origPopover');
  if (!pop || !btnEl) return;
  const orig = String(btnEl.getAttribute('data-orig') || '').trim();
  const url = String(btnEl.getAttribute('data-orig-url') || '').trim();
  if (!orig) return;
  if (pop.style.display === 'block' && pop.dataset.anchorOrig === orig) {
    closeOrigPopover();
    return;
  }
  pop.dataset.anchorOrig = orig;
  const linkHtml = url.startsWith('http')
    ? `<div style="margin-top:7px;display:flex;justify-content:flex-end;"><a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" class="fvg-link" style="font-size:11.3px;">원문 링크 열기 ↗</a></div>`
    : '';
  pop.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:5px;">
      <span style="font-size:10.8px;font-weight:700;color:var(--text-3);">영어 원문</span>
      <button type="button" class="fvg-close" style="width:20px;height:20px;" onclick="closeOrigPopover()" aria-label="닫기">&times;</button>
    </div>
    <div style="font-size:12px;color:var(--text-2);word-break:break-word;">${escapeHtml(orig)}</div>
    ${linkHtml}
  `;
  pop.style.display = 'block';
  const rect = btnEl.getBoundingClientRect();
  const popW = Math.min(350, window.innerWidth - 24);
  pop.style.width = popW + 'px';
  const left = Math.max(12, Math.min(window.innerWidth - popW - 12, rect.left - 40));
  const spaceBelow = window.innerHeight - rect.bottom;
  const top = spaceBelow > 150 ? rect.bottom + 6 : Math.max(12, rect.top - 135);
  pop.style.left = left + 'px';
  pop.style.top = top + 'px';
}

function closeOrigPopover() {
  const pop = document.getElementById('origPopover');
  if (pop) {
    pop.style.display = 'none';
    pop.dataset.anchorOrig = '';
  }
}

function initGlossaryAndDepth() {
  injectBeginnerCardGuides();
  applyDepthMode(getDepthMode());
  document.addEventListener('click', (e) => {
    const opop = document.getElementById('origPopover');
    if (opop && opop.style.display === 'block') {
      if (!opop.contains(e.target) && !(e.target && e.target.closest && e.target.closest('.orig-chip'))) {
        closeOrigPopover();
      }
    }
    const pop = document.getElementById('glossaryPopover');
    if (!pop || pop.style.display !== 'block') return;
    if (pop.contains(e.target) || (e.target && e.target.closest && e.target.closest('.gloss-term'))) return;
    closeGlossaryPopover();
  });
}
