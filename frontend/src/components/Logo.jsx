import { Link } from 'react-router-dom';

// '룡' 글자 로고 (랜딩·로그인·사이드바 공통)
export default function Logo({ size = 'md', to = '/' }) {
  return (
    <Link to={to} className={`logo logo-${size}`}>
      <div className="logo-mark">룡</div>
      <div>
        <div className="logo-title">룡이케어</div>
        {size === 'md' && <div className="logo-sub">만성질환 관리 AI</div>}
      </div>
    </Link>
  );
}
