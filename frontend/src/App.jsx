import { useEffect, useState } from 'react';
import { NavLink, Route, Routes, Navigate, Outlet } from 'react-router-dom';
import { MessageCircle, Pill, LineChart, UserRound } from 'lucide-react';
import ChatPage from './pages/ChatPage';
import DrugCheckPage from './pages/DrugCheckPage';
import RecordsPage from './pages/RecordsPage';
import ProfilePage from './pages/ProfilePage';
import LandingPage from './pages/LandingPage';
import LoginPage from './pages/LoginPage';
import Logo from './components/Logo';
import { RequireAuth } from './auth';

const NAV = [
  { to: '/chat', label: '증상 대화', icon: MessageCircle },
  { to: '/drugs', label: '약 검토', icon: Pill },
  { to: '/records', label: '증상 기록', icon: LineChart },
  { to: '/profile', label: '내 정보', icon: UserRound },
];

export default function App() {
  const [largeText, setLargeText] = useState(() => localStorageGet('largeText') === '1');

  useEffect(() => {
    document.documentElement.classList.toggle('large-text', largeText);
    localStorageSet('largeText', largeText ? '1' : '0');
  }, [largeText]);

  return (
    <Routes>
      {/* 로그인 전 */}
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />

      {/* 로그인 후 (사이드바/탭바 레이아웃) */}
      <Route
        element={
          <RequireAuth>
            <AppLayout />
          </RequireAuth>
        }
      >
        <Route path="/chat" element={<ChatPage />} />
        <Route path="/drugs" element={<DrugCheckPage />} />
        <Route path="/records" element={<RecordsPage />} />
        <Route
          path="/profile"
          element={<ProfilePage largeText={largeText} setLargeText={setLargeText} />}
        />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

function AppLayout() {
  return (
    <div className="app">
      <aside className="sidebar">
        <Logo />
        <nav className="side-nav">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} className="side-link">
              <Icon size={22} strokeWidth={1.8} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <p className="side-foot">
          본 서비스는 의학적 진단을 대신하지 않습니다.
          <br />응급 시 119에 연락하세요.
        </p>
      </aside>

      <main className="main">
        <Outlet />
      </main>

      <nav className="tabbar">
        {NAV.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to} className="tab-link">
            <Icon size={24} strokeWidth={1.8} />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}

function localStorageGet(k) {
  try { return localStorage.getItem(k); } catch { return null; }
}
function localStorageSet(k, v) {
  try { localStorage.setItem(k, v); } catch { /* ignore */ }
}
