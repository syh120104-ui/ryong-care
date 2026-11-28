import { useEffect, useRef, useState } from 'react';
import { Send, Mic, ShieldCheck, FileText, AlertTriangle, Activity, RotateCcw, WifiOff } from 'lucide-react';
import Avatar from '../components/Avatar';
import StatusBadge from '../components/StatusBadge';
import { initialMessages, quickReplies, demoUser } from '../data/mock';
import { sendChat, chatErrorMessage } from '../api/client';

const now = () =>
  new Date().toLocaleTimeString('ko-KR', { hour: 'numeric', minute: '2-digit' });

export default function ChatPage() {
  const [messages, setMessages] = useState(initialMessages);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [suggestions, setSuggestions] = useState(quickReplies);
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  async function send(text) {
    const msg = text.trim();
    if (!msg || loading) return;
    setMessages((m) => [...m, { id: crypto.randomUUID(), role: 'user', text: msg, time: now() }]);
    setInput('');
    setSuggestions([]);
    setLoading(true);
    try {
      const res = await sendChat(msg);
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
        <div className="chat-date">2026년 10월 30일 금요일</div>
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

        {m.assessment && (
          <div className="assess-card">
            <div className="assess-top">
              <Activity size={16} />
              <span>증상 상태 판정</span>
              <StatusBadge status={m.assessment.status} />
            </div>
            <div className="assess-body">
              <div>
                <div className="assess-label">증상</div>
                <div className="assess-value">{m.assessment.symptom}</div>
              </div>
              <div>
                <div className="assess-label">이전</div>
                <div className="assess-value">
                  {m.assessment.scale} {m.assessment.prev}
                </div>
              </div>
              <div>
                <div className="assess-label">오늘</div>
                <div className="assess-value strong">
                  {m.assessment.scale} {m.assessment.score}
                </div>
              </div>
            </div>
          </div>
        )}

        {m.sources && (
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
