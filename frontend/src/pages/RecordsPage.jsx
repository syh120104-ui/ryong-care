import { useState } from 'react';
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
} from 'recharts';
import { Wind, Gauge, HeartPulse, CalendarDays } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import StatusBadge from '../components/StatusBadge';
import { symptomHistory, symptomLogs, demoUser } from '../data/mock';

const TABS = [
  { key: 'mmrc', label: '호흡곤란 (mMRC)', domain: [0, 4] },
  { key: 'nrs', label: '통증 (NRS)', domain: [0, 10] },
  { key: 'bp', label: '혈압', domain: [60, 160] },
];

export default function RecordsPage() {
  const [tab, setTab] = useState('mmrc');
  const latest = symptomHistory.at(-1);
  const prev = symptomHistory.at(-2);
  const current = TABS.find((t) => t.key === tab);

  return (
    <div className="page">
      <PageHeader title="증상 기록 · 추이" subtitle="대화에서 기록된 증상을 표준 척도로 모아 보여드려요" />

      <div className="stat-row">
        <StatCard icon={Wind} label="호흡곤란 mMRC" value={latest.mmrc} unit="/ 4" diff={latest.mmrc - prev.mmrc} />
        <StatCard icon={Gauge} label="통증 NRS" value={latest.nrs} unit="/ 10" diff={latest.nrs - prev.nrs} />
        <StatCard icon={HeartPulse} label="혈압" value={`${latest.sbp}/${latest.dbp}`} unit="mmHg" diff={latest.sbp - prev.sbp} />
        <div className="stat-card visit">
          <CalendarDays size={20} />
          <div className="stat-label">다음 외래</div>
          <div className="stat-value">{demoUser.nextVisit.slice(5).replace('-', '/')}</div>
          <div className="stat-sub">{demoUser.hospital}</div>
        </div>
      </div>

      <section className="card">
        <div className="card-head">
          <h2 className="card-title">최근 4주 변화</h2>
          <div className="seg">
            {TABS.map((t) => (
              <button key={t.key} className={tab === t.key ? 'on' : ''} onClick={() => setTab(t.key)}>
                {t.label}
              </button>
            ))}
          </div>
        </div>
        <div className="chart-wrap">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={symptomHistory} margin={{ top: 10, right: 16, left: -16, bottom: 0 }}>
              <CartesianGrid stroke="#E6EBF5" vertical={false} />
              <XAxis dataKey="date" tick={{ fill: '#6B7689', fontSize: 12 }} axisLine={false} tickLine={false} />
              <YAxis domain={current.domain} tick={{ fill: '#6B7689', fontSize: 12 }} axisLine={false} tickLine={false} allowDecimals={false} />
              <Tooltip contentStyle={{ borderRadius: 12, border: '1px solid #E1E7F2' }} />
              {tab === 'bp' ? (
                <>
                  <Legend />
                  <Line name="수축기" dataKey="sbp" stroke="#3B6FE0" strokeWidth={2.5} dot={{ r: 3 }} />
                  <Line name="이완기" dataKey="dbp" stroke="#93B0EE" strokeWidth={2.5} dot={{ r: 3 }} />
                </>
              ) : (
                <Line name={current.label} dataKey={tab} stroke="#3B6FE0" strokeWidth={2.5} dot={{ r: 4 }} />
              )}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>

      <section className="card">
        <h2 className="card-title">대화 기록에서 추출된 증상</h2>
        <ul className="log-list">
          {symptomLogs.map((l) => (
            <li key={l.id}>
              <div className="log-date">{l.date.slice(5).replace('-', '/')}</div>
              <div className="log-main">
                <div className="log-top">
                  <strong>{l.symptom}</strong>
                  <span className="log-score">{l.scale} {l.prev} → {l.score}</span>
                  <StatusBadge status={l.status} />
                </div>
                <p className="log-text">“{l.text}”</p>
              </div>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function StatCard({ icon: Icon, label, value, unit, diff }) {
  const status = diff > 0 ? '악화' : diff < 0 ? '호전' : '유지';
  return (
    <div className="stat-card">
      <div className="stat-top">
        <Icon size={20} />
        <StatusBadge status={status} />
      </div>
      <div className="stat-label">{label}</div>
      <div className="stat-value">
        {value} <span>{unit}</span>
      </div>
      <div className="stat-sub">직전 기록 대비</div>
    </div>
  );
}
