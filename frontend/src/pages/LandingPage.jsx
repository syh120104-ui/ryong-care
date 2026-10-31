import { Link } from 'react-router-dom';
import { Smile, MessageCircle, Pill, LineChart, ShieldCheck, ArrowRight } from 'lucide-react';
import Logo from '../components/Logo';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../auth';

const FEATURES = [
  {
    icon: MessageCircle,
    title: '말로 하는 증상 기록',
    desc: '"오늘 숨이 좀 차요"처럼 편하게 말하면 표준 척도(mMRC, NRS)로 바꿔 기록해요.',
  },
  {
    icon: LineChart,
    title: '악화 · 호전 판정',
    desc: '지난 기록과 비교해 상태 변화를 알려주고, 필요하면 내원을 권해 드려요.',
  },
  {
    icon: Pill,
    title: '일반의약품 병용 검토',
    desc: '식약처 DUR 정보로 지금 먹는 약과 함께 먹어도 되는지 근거와 함께 확인해요.',
  },
  {
    icon: ShieldCheck,
    title: '안전한 개인정보',
    desc: '대화 속 개인정보는 AI에 전달되기 전에 가려지고, 답변에는 출처를 표시해요.',
  },
];

export default function LandingPage() {
  const { user } = useAuth();
  const cta = user ? { to: '/chat', label: '룡이와 대화하기' } : { to: '/login', label: '로그인 하기' };

  return (
    <div className="landing">
      <header className="land-header">
        <Logo size="lg" />
        <nav className="land-nav">
          <a href="#features">주요 기능</a>
          <Link to="/login">로그인</Link>
        </nav>
        <Link to={cta.to} className="btn-primary btn-lg">
          {user ? '시작하기' : '로그인'}
        </Link>
      </header>

      <section className="hero">
        <div className="hero-circle" />
        <div className="hero-inner">
          <span className="hero-badge">만성질환 관리 AI 도우미</span>
          <h1 className="hero-title">
            말로 하면,
            <br className="br-mobile" /> 룡이가 기록합니다
          </h1>
          <p className="hero-desc">
            로그인하고 챗봇 룡이와 이야기만 나누세요. 증상은 저절로 기록되고,
            일반의약품을 함께 먹어도 되는지도 바로 확인해 드립니다.
          </p>
          <Link to={cta.to} className="btn-primary btn-xl">
            {cta.label}
          </Link>

          <div className="preview-card">
            <div className="preview-head">
              <div className="preview-avatar"><Smile size={30} strokeWidth={2} /></div>
              <div>
                <div className="preview-name">룡이</div>
                <div className="preview-sub">COPD · 고혈압 관리 중</div>
              </div>
              <span className="preview-chip">비식별화</span>
            </div>
            <div className="preview-body">
              <div className="pv-bubble bot">김영수 어르신, 오늘 숨은 어떠세요?</div>
              <div className="pv-bubble user">계단 한 층은 쉬지 않고 올라갔어요</div>
              <div className="pv-bubble bot">
                지난번보다 좋아지셨네요! 오늘 기록은 저장해 둘게요.
                <div className="pv-assess">
                  <span>호흡곤란 · mMRC 2 → 1</span>
                  <StatusBadge status="호전" />
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section id="features" className="features">
        <h2>룡이케어가 도와드리는 일</h2>
        <div className="feature-grid">
          {FEATURES.map(({ icon: Icon, title, desc }) => (
            <div key={title} className="feature">
              <div className="feature-icon"><Icon size={26} strokeWidth={1.8} /></div>
              <h3>{title}</h3>
              <p>{desc}</p>
            </div>
          ))}
        </div>
        <Link to={cta.to} className="feature-cta">
          {cta.label} <ArrowRight size={18} />
        </Link>
      </section>

      <footer className="land-foot">
        룡스튜디오 · 본 서비스는 의학적 진단을 대신하지 않습니다. 응급 시 119에 연락하세요.
      </footer>
    </div>
  );
}
