// 백엔드 연동 지점
// - frontend/.env 에 VITE_USE_MOCK=false 를 넣으면 실제 백엔드(VITE_API_BASE)로 요청합니다.
// - 설정이 없으면 아래의 가짜(mock) 응답으로 동작합니다.
// - 요청/응답 형식은 docs/API.md 참고
import { drugDB } from '../data/mock';

export const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000';
export const USE_MOCK = import.meta.env.VITE_USE_MOCK !== 'false';

export class ApiError extends Error {
  constructor(status, detail) {
    super(detail || `API 오류 ${status}`);
    this.status = status; // 0 = 서버에 연결 자체를 못 함
  }
}

async function request(path, options = {}) {
  let res;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    });
  } catch {
    throw new ApiError(0, '서버에 연결하지 못했어요.');
  }
  if (!res.ok) {
    let detail = '';
    try { detail = (await res.json()).detail ?? ''; } catch { /* JSON 아님 */ }
    throw new ApiError(res.status, typeof detail === 'string' ? detail : '');
  }
  return res.json();
}

// 채팅 오류를 사용자에게 보여줄 문장으로 바꾼다 (백엔드: 429 횟수 제한, 503 DB, 500 생성 실패)
export function chatErrorMessage(err) {
  const status = err?.status;
  if (status === 0) return '서버에 연결하지 못했어요. 인터넷 연결을 확인하고 잠시 후 다시 보내주세요.';
  if (status === 429) return '질문이 조금 많았어요. 1분 정도 기다렸다가 다시 보내주세요.';
  if (status === 503) return '지금 대화 기록 저장소에 연결할 수 없어요. 잠시 후 다시 시도해 주세요.';
  if (status === 422) return '메시지를 이해하지 못했어요. 2,000자 이내로 다시 적어주세요.';
  if (status === 404) return '사용자 정보를 찾을 수 없어요. 다시 로그인해 주세요.';
  if (status === 403) return '이 대화에 접근할 수 없어요. 다시 로그인해 주세요.';
  return '답변을 만드는 중 문제가 생겼어요. 잠시 후 다시 시도해 주세요.';
}

const wait = (ms) => new Promise((r) => setTimeout(r, ms));

// ---------------------------------------------------------------- 세션
// 로그인한 사용자(이메일)마다 브라우저에 세션 ID를 하나 만들어 두고 계속 쓴다.
// → 사용자끼리 대화 기록·직전 증상 점수가 섞이지 않고, 새로고침해도 같은 대화를 이어간다.
// (이메일 자체는 서버로 보내지 않고 무작위 ID만 보낸다)
export function getSessionId(user) {
  const key = `ryong-session:${user?.email ?? 'guest'}`;
  try {
    let id = localStorage.getItem(key);
    if (!id) {
      id = `s-${crypto.randomUUID()}`;
      localStorage.setItem(key, id);
    }
    return id;
  } catch {
    return 'demo';
  }
}

// DB users 테이블의 환자 id (있으면 에이전트가 기저질환·복용 약을 참고). frontend/.env 의 VITE_USER_ID
const USER_ID = import.meta.env.VITE_USER_ID ? Number(import.meta.env.VITE_USER_ID) : undefined;
const USE_ID_OK = () => Number.isInteger(USER_ID) && USER_ID > 0;

/**
 * 대화 기록 — GET /chat?sessionId=
 * 응답: [{ id, sender: 'user'|'assistant', text, assessment, sources, followUp, emergency, createdAt }]
 */
export async function getChatHistory(sessionId) {
  if (USE_MOCK) return [];
  return request(`/chat?sessionId=${encodeURIComponent(sessionId)}`);
}

/**
 * 증상 대화 — POST /chat
 * 응답 예: { text, assessment?: { symptom, scale, score, prev, status }, sources?: [] }
 */
export async function sendChat(message, sessionId = 'demo') {
  if (!USE_MOCK) {
    const body = { session_id: sessionId, message };
    if (USE_ID_OK()) body.user_id = USER_ID;
    return request('/chat', { method: 'POST', body: JSON.stringify(body) });
  }
  await wait(900);
  const t = message.replace(/\s/g, '');

  if (/가슴이찢|의식|피를토|숨을못쉬/.test(t)) {
    return {
      emergency: true,
      text: '⚠️ 응급 상황일 수 있어요. 지금 바로 119에 연락하거나 가까운 응급실을 방문하세요.',
    };
  }
  if (/숨|호흡|헉헉/.test(t)) {
    return {
      text: '숨이 차시는군요. 조금 더 여쭤볼게요.\n평지를 걸을 때도 숨이 차서 멈춰야 하나요, 아니면 계단이나 언덕을 오를 때만 그런가요?',
      followUp: ['계단 오를 때만 그래요', '평지 걷다가도 쉬어요', '옷 입을 때도 숨차요'],
    };
  }
  if (/계단|평지|옷입/.test(t)) {
    const score = /옷입/.test(t) ? 4 : /평지/.test(t) ? 3 : 1;
    const status = score > 2 ? '악화' : score < 2 ? '호전' : '유지';
    return {
      text:
        status === '악화'
          ? '지난 기록(mMRC 2)보다 숨참이 심해졌어요. 처방받은 흡입기를 정확히 사용하고 계신지 확인해 주시고, 2~3일 내 호전이 없으면 외래 일정보다 일찍 병원에 방문하시길 권해요.'
          : '지난 기록(mMRC 2)보다 좋아지셨어요! 지금처럼 하루 20~30분 가벼운 걷기를 유지해 보세요. 오늘 기록은 증상 추이에 저장해 둘게요.',
      assessment: { symptom: '호흡곤란', scale: 'mMRC', score, prev: 2, status },
      sources: ['대한결핵및호흡기학회 COPD 진료지침', '질병관리청 국가건강정보포털'],
    };
  }
  if (/기침|가래/.test(t)) {
    return {
      text: '기침이 심해지셨군요. 가래 색깔이 평소와 다르게 노랗거나 초록색인가요? 열도 있으신가요?',
      followUp: ['가래 색이 변했어요', '열은 없어요'],
    };
  }
  if (/머리|두통/.test(t)) {
    return {
      text: '두통이 있으시군요. 오늘 혈압을 재보셨나요? 수치를 알려주시면 지난 기록과 비교해 드릴게요.',
      followUp: ['145/90 이에요', '아직 안 쟀어요'],
    };
  }
  return {
    text: '말씀 감사해요! 오늘 컨디션을 기록해 둘게요. 혹시 새로 드시는 약이 있으면 "약 검토" 탭에서 함께 먹어도 되는지 확인해 보세요.',
  };
}

/**
 * 약 병용 검토 — GET /drugs/check?name=&current=&age=&conditions=
 * (약품명 → 품목·성분 → DUR 병용금기·노인주의 → e약은요 주의사항)
 * opts: { current: ['암로디핀', ...], age: 72, conditions: ['고혈압', 'COPD'] }
 */
export async function checkDrug(name, opts = {}) {
  if (!USE_MOCK) {
    const q = new URLSearchParams({ name });
    if (opts.current?.length) q.set('current', opts.current.join(','));
    if (opts.age != null) q.set('age', String(opts.age));
    if (opts.conditions?.length) q.set('conditions', opts.conditions.join(','));
    try {
      return await request(`/drugs/check?${q.toString()}`);
    } catch {
      return {
        query: name, level: 'unknown', title: '지금은 확인할 수 없어요',
        summary: '서버에 연결하지 못했어요. 함께 복용해도 되는지는 약사·의사와 상담해 주세요.',
        cautions: [], sources: [],
      };
    }
  }
  await wait(800);
  const key = Object.keys(drugDB).find((k) => name.includes(k) || k.includes(name));
  if (!key) return { notFound: true, query: name };
  return drugDB[key];
}
