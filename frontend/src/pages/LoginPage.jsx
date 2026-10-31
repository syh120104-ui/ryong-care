import { useState } from 'react';
import { useLocation, useNavigate, Navigate } from 'react-router-dom';
import { Mail, Lock, UserRound, Loader2, Eye, EyeOff } from 'lucide-react';
import Logo from '../components/Logo';
import { useAuth } from '../auth';

export default function LoginPage() {
  const { user, login, signup } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const [mode, setMode] = useState('login'); // 'login' | 'signup'
  const [form, setForm] = useState({ name: '', email: '', password: '' });
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  if (user) return <Navigate to="/chat" replace />;

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      if (mode === 'login') await login(form.email, form.password);
      else await signup(form.name, form.email, form.password);
      nav(loc.state?.from ?? '/chat', { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function demo() {
    setLoading(true);
    await login('demo@ryong.care', 'demo1234');
    nav('/chat', { replace: true });
  }

  return (
    <div className="login-page">
      <div className="hero-circle" />
      <div className="login-top">
        <Logo size="lg" />
      </div>

      <div className="login-card">
        <h1>{mode === 'login' ? '다시 오셨네요!' : '처음 오셨나요?'}</h1>
        <p className="login-desc">
          {mode === 'login'
            ? '로그인하고 오늘의 몸 상태를 룡이에게 알려주세요.'
            : '간단히 가입하고 룡이와 건강 관리를 시작하세요.'}
        </p>

        <div className="seg login-seg">
          <button className={mode === 'login' ? 'on' : ''} onClick={() => { setMode('login'); setError(''); }}>
            로그인
          </button>
          <button className={mode === 'signup' ? 'on' : ''} onClick={() => { setMode('signup'); setError(''); }}>
            회원가입
          </button>
        </div>

        <form onSubmit={submit} className="login-form">
          {mode === 'signup' && (
            <Field icon={UserRound} label="이름">
              <input value={form.name} onChange={set('name')} placeholder="홍길동" autoComplete="name" />
            </Field>
          )}
          <Field icon={Mail} label="이메일">
            <input type="email" value={form.email} onChange={set('email')} placeholder="example@email.com" autoComplete="email" />
          </Field>
          <Field icon={Lock} label="비밀번호">
            <input
              type={showPw ? 'text' : 'password'}
              value={form.password}
              onChange={set('password')}
              placeholder={mode === 'signup' ? '6자 이상' : '비밀번호'}
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
            />
            <button type="button" className="icon-btn sm" onClick={() => setShowPw(!showPw)} aria-label="비밀번호 보기">
              {showPw ? <EyeOff size={18} /> : <Eye size={18} />}
            </button>
          </Field>

          {error && <div className="form-error">{error}</div>}

          <button type="submit" className="btn-primary btn-block" disabled={loading}>
            {loading ? <Loader2 className="spin-white" size={20} /> : mode === 'login' ? '로그인' : '가입하고 시작하기'}
          </button>
        </form>

        <div className="divider"><span>또는</span></div>
        <button className="btn-outline btn-block" onClick={demo} disabled={loading}>
          데모 계정으로 둘러보기
        </button>
      </div>

      <p className="login-foot">본 서비스는 의학적 진단을 대신하지 않습니다.</p>
    </div>
  );
}

function Field({ icon: Icon, label, children }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      <div className="field-box">
        <Icon size={20} />
        {children}
      </div>
    </label>
  );
}
