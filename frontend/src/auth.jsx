// 간단한 로그인 상태 관리 (데모용)
// 백엔드 연동 시 login()/signup() 안에서 실제 API(POST /auth/login 등)를 호출하도록 바꾸면 됩니다.
import { createContext, useContext, useState } from 'react';
import { Navigate, useLocation } from 'react-router-dom';

const AuthContext = createContext(null);
const KEY = 'ryong-user';

function load() {
  try { return JSON.parse(localStorage.getItem(KEY)); } catch { return null; }
}
function save(u) {
  try { u ? localStorage.setItem(KEY, JSON.stringify(u)) : localStorage.removeItem(KEY); } catch { /* ignore */ }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(load);

  async function login(email, password) {
    await new Promise((r) => setTimeout(r, 500));
    if (!email || !password) throw new Error('이메일과 비밀번호를 입력해 주세요.');
    const u = { email, name: '김영수' }; // 데모: 어떤 계정이든 데모 환자로 로그인
    setUser(u); save(u);
    return u;
  }

  async function signup(name, email, password) {
    await new Promise((r) => setTimeout(r, 500));
    if (!name || !email || !password) throw new Error('모든 항목을 입력해 주세요.');
    if (password.length < 6) throw new Error('비밀번호는 6자 이상이어야 해요.');
    const u = { email, name };
    setUser(u); save(u);
    return u;
  }

  function logout() {
    setUser(null); save(null);
  }

  return (
    <AuthContext.Provider value={{ user, login, signup, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);

// 로그인하지 않았으면 /login 으로 보냄
export function RequireAuth({ children }) {
  const { user } = useAuth();
  const loc = useLocation();
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />;
  return children;
}
