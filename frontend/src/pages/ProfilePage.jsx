import { Stethoscope, Pill, Plus, Type, ShieldCheck, Bell, AlertCircle, X, LogOut } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../auth';
import PageHeader from '../components/PageHeader';
import { demoUser } from '../data/mock';

export default function ProfilePage({ largeText, setLargeText }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const u = { ...demoUser, name: user?.name ?? demoUser.name };
  return (
    <div className="page">
      <PageHeader title="내 정보" subtitle="기저질환과 복용 약을 알려주시면 더 정확하게 도와드릴 수 있어요" />

      <section className="card profile-card">
        <div className="profile-avatar">{u.name[0]}</div>
        <div>
          <div className="profile-name">{u.name}님</div>
          <div className="profile-sub">{u.age}세 · {u.gender} · {u.hospital}</div>
          <div className="profile-email">{user?.email}</div>
        </div>
        <button
          className="btn-ghost logout"
          onClick={() => { logout(); navigate('/'); }}
        >
          <LogOut size={16} /> 로그아웃
        </button>
      </section>

      <div className="grid-2">
        <section className="card">
          <div className="card-head">
            <h2 className="card-title"><Stethoscope size={18} /> 기저질환</h2>
            <button className="btn-ghost"><Plus size={16} /> 추가</button>
          </div>
          <ul className="tag-list">
            {u.conditions.map((c) => (
              <li key={c.name} className="tag">
                <div>
                  <div className="tag-name">{c.name}</div>
                  <div className="tag-sub">{c.since}년부터 · 추적 척도 {c.scale}</div>
                </div>
                <button className="icon-btn sm" aria-label="삭제"><X size={16} /></button>
              </li>
            ))}
          </ul>

          <h3 className="sub-title"><AlertCircle size={16} /> 알레르기</h3>
          <div className="chips">
            {u.allergies.map((a) => <span key={a} className="chip static">{a}</span>)}
          </div>
        </section>

        <section className="card">
          <div className="card-head">
            <h2 className="card-title"><Pill size={18} /> 복용 중인 약</h2>
            <button className="btn-ghost"><Plus size={16} /> 추가</button>
          </div>
          <ul className="tag-list">
            {u.medications.map((m) => (
              <li key={m.code} className="tag">
                <div>
                  <div className="tag-name">{m.name}</div>
                  <div className="tag-sub">{m.ingredient} · {m.dose}</div>
                </div>
                <button className="icon-btn sm" aria-label="삭제"><X size={16} /></button>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="card">
        <h2 className="card-title">설정</h2>
        <SettingRow
          icon={Type}
          title="큰 글씨로 보기"
          desc="화면의 글자를 더 크게 표시해요"
          on={largeText}
          onChange={() => setLargeText(!largeText)}
        />
        <SettingRow icon={Bell} title="증상 기록 알림" desc="매일 오전 9시에 컨디션을 물어봐요" on />
        <SettingRow icon={ShieldCheck} title="개인정보 비식별화" desc="대화 내 이름·연락처 등은 AI에 전달되기 전 가려져요" on locked />
      </section>
    </div>
  );
}

function SettingRow({ icon: Icon, title, desc, on, onChange, locked }) {
  return (
    <div className="setting-row">
      <div className="setting-icon"><Icon size={20} /></div>
      <div className="setting-text">
        <div className="setting-title">{title}</div>
        <div className="setting-desc">{desc}</div>
      </div>
      <button
        className={`switch ${on ? 'on' : ''}`}
        onClick={onChange}
        disabled={locked}
        aria-pressed={!!on}
        aria-label={title}
      >
        <span />
      </button>
    </div>
  );
}
