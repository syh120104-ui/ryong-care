// 데모용 가짜 데이터 — 백엔드(LangGraph/FastAPI) 연동 전까지 사용
// 백엔드 연동 시 src/api/client.js 의 함수만 실제 API 호출로 교체하면 됩니다.

export const demoUser = {
  name: '김영수',
  age: 72,
  gender: '남',
  conditions: [
    { name: '만성폐쇄성폐질환(COPD)', since: '2019', scale: 'mMRC' },
    { name: '고혈압', since: '2015', scale: '혈압' },
  ],
  medications: [
    { name: '스피리바 레스피맷', ingredient: '티오트로피움', dose: '1일 1회 2흡입', code: 'A01' },
    { name: '노바스크정 5mg', ingredient: '암로디핀', dose: '1일 1회 1정', code: 'A02' },
    { name: '아토젯정', ingredient: '아토르바스타틴/에제티미브', dose: '1일 1회 1정', code: 'A03' },
  ],
  allergies: ['페니실린'],
  nextVisit: '2026-11-18',
  hospital: '서울○○병원 호흡기내과',
};

// 증상 기록 (NRS: 0~10 통증, mMRC: 0~4 호흡곤란)
export const symptomHistory = [
  { date: '10/02', mmrc: 2, nrs: 3, sbp: 138, dbp: 86 },
  { date: '10/06', mmrc: 2, nrs: 2, sbp: 135, dbp: 84 },
  { date: '10/10', mmrc: 1, nrs: 2, sbp: 130, dbp: 82 },
  { date: '10/14', mmrc: 2, nrs: 3, sbp: 134, dbp: 85 },
  { date: '10/18', mmrc: 2, nrs: 4, sbp: 141, dbp: 88 },
  { date: '10/22', mmrc: 3, nrs: 4, sbp: 145, dbp: 90 },
  { date: '10/26', mmrc: 3, nrs: 5, sbp: 143, dbp: 89 },
  { date: '10/30', mmrc: 2, nrs: 3, sbp: 136, dbp: 85 },
];

export const symptomLogs = [
  {
    id: 1, date: '2026-10-30', symptom: '호흡곤란', code: 'SYM-DYS',
    scale: 'mMRC', score: 2, prev: 3, status: '호전',
    text: '어제보다 숨찬 게 좀 나아졌어요. 계단 한 층은 쉬지 않고 올라갔어요.',
  },
  {
    id: 2, date: '2026-10-26', symptom: '가슴 답답함', code: 'SYM-CHT',
    scale: 'NRS', score: 5, prev: 4, status: '악화',
    text: '아침에 가슴이 좀 답답하고 기침이 많이 나와요.',
  },
  {
    id: 3, date: '2026-10-22', symptom: '호흡곤란', code: 'SYM-DYS',
    scale: 'mMRC', score: 3, prev: 2, status: '악화',
    text: '평지를 100미터 걷다가 숨이 차서 쉬었어요.',
  },
  {
    id: 4, date: '2026-10-18', symptom: '두통', code: 'SYM-HDA',
    scale: 'NRS', score: 4, prev: 3, status: '유지',
    text: '뒷머리가 조금 묵직해요. 혈압 재보니 141/88이에요.',
  },
];

export const initialMessages = [
  {
    id: 'm0',
    role: 'bot',
    text: '안녕하세요, 김영수님! 저는 건강 관리 도우미 룡이예요 🐉\n오늘 몸 상태는 어떠세요? 숨차는 정도, 기침, 두통처럼 느끼신 그대로 편하게 말씀해 주세요.',
    time: '오전 9:02',
  },
];

export const quickReplies = [
  '오늘은 숨이 좀 차요',
  '기침이 심해졌어요',
  '머리가 아파요',
  '컨디션 괜찮아요',
];

// 약 병용 검토 데모 결과 (식약처 DUR / e약은요 API 응답을 가정)
export const drugDB = {
  '타이레놀': {
    product: '타이레놀정 500mg', ingredient: '아세트아미노펜', code: 'B101',
    level: 'safe', title: '함께 복용 가능',
    summary: '현재 복용 중인 약과 병용금기·중복 성분이 확인되지 않았어요.',
    cautions: ['1일 최대 4,000mg(8정)을 넘기지 마세요.', '음주 시 간 손상 위험이 커져요.'],
    sources: ['식약처 DUR 병용금기 조회', 'e약은요 의약품개요정보'],
  },
  '판콜': {
    product: '판콜에이내복액', ingredient: '아세트아미노펜/클로르페니라민/dl-메틸에페드린 등', code: 'B202',
    level: 'caution', title: '주의 필요',
    summary: '에페드린 계열 성분이 혈압을 올릴 수 있어 고혈압 환자는 주의가 필요해요.',
    cautions: ['복용 전 약사·의사와 상담하세요.', '복용 중 두근거림, 두통이 생기면 중단하세요.', '항히스타민 성분으로 졸릴 수 있어요.'],
    sources: ['식약처 DUR 특정연령/질환 주의', 'e약은요 의약품개요정보'],
  },
  '이부프로펜': {
    product: '부루펜정 200mg', ingredient: '이부프로펜', code: 'B303',
    level: 'danger', title: '복용 전 상담 필요',
    summary: '소염진통제(NSAIDs)는 혈압을 올리고 혈압약 효과를 떨어뜨릴 수 있어요.',
    cautions: ['장기 복용은 피하세요.', '대신 아세트아미노펜 계열을 고려해 보세요.', '복용 전 담당 의사·약사와 상담하세요.'],
    sources: ['식약처 DUR 병용주의', '서울대학교병원 의학정보'],
  },
};

export const recentDrugSearches = ['타이레놀', '판콜', '이부프로펜'];
