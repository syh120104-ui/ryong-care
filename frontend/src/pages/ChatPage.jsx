import { useEffect, useMemo, useRef, useState } from 'react';
import { Send, Mic, ShieldCheck, FileText, AlertTriangle, Activity, RotateCcw, WifiOff } from 'lucide-react';
import Avatar from '../components/Avatar';
import StatusBadge from '../components/StatusBadge';
import { initialMessages, quickReplies, demoUser } from '../data/mock';
import { sendChat, chatErrorMessage, getChatHistory, getSessionId } from '../api/client';
import { useAuth } from '../auth';

const now = () =>
  new Date().toLocaleTimeString('ko-KR', { hour: 'numeric', minute: '2-digit' });

const timeOf = (iso) =>
  iso ? new Date(iso).toLocaleTimeString('ko-KR', { hour: 'numeric', minute: '2-digit' }) : '';

// 서버 대화 기록 → 화면 메시지
const fromHistory = (h) => ({
  id: `h-${h.id}`,
  role: h.sender === 'user' ? 'user' : 'bot',
  text: h.text,
  time: timeOf(h.createdAt),
  assessments: h.assessments?.length ? h.assessments : h.assessment ? [h.assessment] : [],
  sources: h.sources ?? [],
  emergency: h.emergency,
});

export default function ChatPage() {
  const { user } = useAuth();
  const sessionId = useMemo(() => getSessionId(user), [user]);
  const greeting = useMemo(
    () => initialMessages.map((m) => ({ ...m, time: now(), text: m.text.replace('김영수', user?.name ?? '김영수') })),
    [user],
  );
  const [messages, setMessages] = useState(greeting);
  const [historyNote, setHistoryNote] = useState('');
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [suggestions, setSuggestions] = useState(quickReplies);
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  // 들어올 때 이전 대화 불러오기 (새로고침해도 이어서 보이게)
  useEffect(() => {
    let alive = true;
    getChatHistory(sessionId)
      .then((items) => {
        if (!alive || !items?.length) return;
        setMessages([...greeting, ...items.map(fromHistory)]);
        setSuggestions([]);
        setHistoryNote(`이전 대화 ${items.length}개를 불러왔어요`);
      })
      .catch(() => alive && setHistoryNote('이전 대화를 불러오지 못했어요'));
    return () => { alive = false; };
  }, [sessionId, greeting]);

  async function send(text) {
    const msg = text.trim();
    if (!msg || loading) return;
    setMessages((m) => [...m, { id: crypto.randomUUID(), role: 'user', text: msg, time: now() }]);
    setInput('');
    setSuggestions([]);
    setLoading(true);
    try {
      const res = await sendChat(msg, sessionId);
      setMessages((m) => [...m, { id: crypto.randomUUID(), role: 'bot', time: now(), ...res }]);
      setSuggestions(res.followUp ?? []);
    } catch (err) {
      // 서버 오류여도 화면이 멈추지 않게 안내 말풍선 + 다시 보내기 버튼
      setMessages((m) => [...m, {
        id: crypto.randomUUID(), role: 'bot', time: now(),
        error: true, text: chatErrorMessage(err), retry: msg,
      }]);
    } finally {
      setLoading(false);
    }
  }

  function retry(id, msg) {
    setMessages((m) => m.filter((x) => x.id !== id)); // 실패 말풍선은 지우고
    setMessages((m) => (m.at(-1)?.role === 'user' && m.at(-1)?.text === msg ? m.slice(0, -1) : m));
    send(msg);
  }

  return (
    <div className="chat-page">
      <header className="chat-header">
        <Avatar size={42} />
        <div className="chat-header-text">
          <h1>룡이</h1>
          <p>
            <span className="dot-online" /> {demoUser.conditions.map((c) => c.name.split('(')[0]).join(' · ')} 관리 중
          </p>
        </div>
        <div className="chat-header-chip">
          <ShieldCheck size={16} /> 개인정보 비식별화
        </div>
      </header>

      <div className="chat-scroll">
        <div className="chat-date">
          {new Date().toLocaleDateString('ko-KR', { year: 'numeric', month: 'long', day: 'numeric', weekday: 'long' })}
        </div>
        {historyNote && <div className="chat-date">{historyNote}</div>}
        {messages.map((m) => (
          <Message key={m.id} m={m} onRetry={retry} disabled={loading} />
        ))}
        {loading && (
          <div className="msg-row bot">
            <Avatar />
            <div className="bubble bot typing">
              <span /><span /><span />
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>

      <div className="chat-input-area">
        {suggestions.length > 0 && (
          <div className="chips">
            {suggestions.map((s) => (
              <button key={s} className="chip" onClick={() => send(s)}>
                {s}
              </button>
            ))}
          </div>
        )}
        <form
          className="chat-input"
          onSubmit={(e) => {
            e.preventDefault();
            send(input);
          }}
        >
          <button type="button" className="icon-btn" aria-label="음성 입력">
            <Mic size={22} />
          </button>
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="오늘 몸 상태를 편하게 적어주세요"
          />
          <button type="submit" className="send-btn" disabled={!input.trim() || loading} aria-label="보내기">
            <Send size={20} />
          </button>
        </form>
      </div>
    </div>
  );
}

// 한 답변의 판정 목록 (새 백엔드: assessments, 예전 형식: assessment 하나)
const assessmentsOf = (m) => (m.assessments?.length ? m.assessments : m.assessment ? [m.assessment] : []);

// 척도별 점수 표시: 혈압은 mmHg, 직전 기록이 없으면 '없음'
function scoreText(scale, value) {
  if (value === null || value === undefined) return '없음';
  if (scale === 'BP') return `${value} mmHg`;
  return `${scale} ${value}`;
}

function Message({ m, onRetry, disabled }) {
  if (m.role === 'user') {
    return (
      <div className="msg-row user">
        <span className="msg-time">{m.time}</span>
        <div className="bubble user">{m.text}</div>
      </div>
    );
  }
  if (m.error) {
    return (
      <div className="msg-row bot">
        <Avatar />
        <div className="bot-col">
          <div className="bubble bot error">
            <WifiOff size={18} className="emg-icon" />
            {m.text}
          </div>
          <button className="retry-btn" onClick={() => onRetry(m.id, m.retry)} disabled={disabled}>
            <RotateCcw size={16} /> 다시 보내기
          </button>
          <span className="msg-time">{m.time}</span>
        </div>
      </div>
    );
  }
  return (
    <div className="msg-row bot">
      <Avatar />
      <div className="bot-col">
        <div className={`bubble bot ${m.emergency ? 'emergency' : ''}`}>
          {m.emergency && <AlertTriangle size={18} className="emg-icon" />}
          {m.text}
        </div>

        {assessmentsOf(m).map((a) => (
          <div key={a.scale} className="assess-card">
            <div className="assess-top">
              <Activity size={16} />
              <span>증상 상태 판정</span>
              <StatusBadge status={a.status} />
            </div>
            <div className="assess-body">
              <div>
                <div className="assess-label">증상</div>
                <div className="assess-value">{a.symptom}</div>
              </div>
              <div>
                <div className="assess-label">이전</div>
                <div className="assess-value">{scoreText(a.scale, a.prev)}</div>
              </div>
              <div>
                <div className="assess-label">오늘</div>
                <div className="assess-value strong">{scoreText(a.scale, a.score)}</div>
              </div>
            </div>
          </div>
        ))}

        {m.sources?.length > 0 && (
          <div className="sources">
            <FileText size={14} />
            <span>출처: {m.sources.join(' · ')}</span>
          </div>
        )}
        <span className="msg-time">{m.time}</span>
      </div>
    </div>
  );
}
