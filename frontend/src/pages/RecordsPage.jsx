import { useEffect, useMemo, useState } from 'react';
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
} from 'recharts';
import { Wind, Gauge, HeartPulse, CalendarDays, Info, Loader2 } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import StatusBadge from '../components/StatusBadge';
import { symptomHistory, symptomLogs, demoUser } from '../data/mock';
import { getChatHistory, getSessionId } from '../api/client';
import { useAuth } from '../auth';

// 척도별 표시 설정 (백엔드 assess_symptom_progression 의 scale: mMRC / NRS / BP)
const SCALES = {
  mMRC: { label: '호흡곤란 (mMRC)', short: '호흡곤란 mMRC', icon: Wind, domain: [0, 4], unit: '/ 4' },
  NRS: { label: '통증 (NRS)', short: '통증 NRS', icon: Gauge, domain: [0, 10], unit: '/ 10' },
  BP: { label: '혈압 (수축기)', short: '수축기 혈압', icon: HeartPulse, domain: [80, 200], unit: 'mmHg' },
};

const fmtDate = (iso) => {
  if (!iso) return '';
  const d = new Date(iso);
  return `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
};

// 대화 기록 → 판정 기록 [{ id, date, symptom, scale, score, prev, status, text }]
function toRecords(history) {
  const records = [];
  history.forEach((h, i) => {
    if (h.sender !== 'assistant') return;
    // 한 답변에 판정이 여러 개일 수 있다 (예: 두통 + 혈압)
    const list = h.assessments?.length ? h.assessments : h.assessment ? [h.assessment] : [];
    const userMsg = [...history.slice(0, i)].reverse().find((x) => x.sender === 'user');
    list.forEach((a) => {
      if (!SCALES[a.scale]) return;
      records.push({ id: `${h.id}-${a.scale}`, date: fmtDate(h.createdAt), ...a, text: userMsg?.text ?? '' });
    });
  });
  return records;
}

// 예시 데이터(mock)를 같은 모양으로 바꿔서, 실제 기록이 없을 때 보여준다
function demoRecords() {
  const rows = [];
  symptomHistory.forEach((d, i) => {
    const p = symptomHistory[i - 1];
    rows.push({ id: `m${i}`, date: d.date, symptom: '호흡곤란', scale: 'mMRC', score: d.mmrc, prev: p?.mmrc ?? null });
    rows.push({ id: `n${i}`, date: d.date, symptom: '통증', scale: 'NRS', score: d.nrs, prev: p?.nrs ?? null });
    rows.push({ id: `b${i}`, date: d.date, symptom: '혈압', scale: 'BP', score: d.sbp, prev: p?.sbp ?? null });
  });
  const logs = symptomLogs.map((l) => ({ ...l, date: l.date.slice(5).replace('-', '/') }));
  return { rows, logs };
}

const statusOf = (score, prev) =>
  prev == null ? '첫 기록' : score > prev ? '악화' : score < prev ? '호전' : '유지';

const scoreText = (scale, v) => (v == null ? '없음' : scale === 'BP' ? `${v}` : `${v}`);

export default function RecordsPage() {
  const { user } = useAuth();
  const sessionId = useMemo(() => getSessionId(user), [user]);
  const [records, setRecords] = useState(null); // null = 불러오는 중
  const [failed, setFailed] = useState(false);
  const [tab, setTab] = useState('mMRC');

  useEffect(() => {
    let alive = true;
    getChatHistory(sessionId)
      .then((h) => alive && setRecords(toRecords(h ?? [])))
      .catch(() => { if (alive) { setRecords([]); setFailed(true); } });
    return () => { alive = false; };
  }, [sessionId]);

  const isDemo = records !== null && records.length === 0;
  const demo = useMemo(() => demoRecords(), []);
  const rows = isDemo ? demo.rows : records ?? [];
  const logs = isDemo ? demo.logs : [...rows].reverse();

  const series = rows.filter((r) => r.scale === tab).map((r) => ({ date: r.date, value: r.score }));
  const latestOf = (scale) => {
    const list = rows.filter((r) => r.scale === scale);
    return list.length ? list[list.length - 1] : null;
  };

  return (
    <div className="page">
      <PageHeader title="증상 기록 · 추이" subtitle="대화에서 기록된 증상을 표준 척도로 모아 보여드려요" />

      {records === null && (
        <div className="result-loading"><Loader2 className="spin" size={22} /> 기록을 불러오고 있어요…</div>
      )}

      {isDemo && (
        <p className="notice">
          <Info size={16} />
          {failed ? '기록을 불러오지 못해 ' : '아직 판정된 증상이 없어 '}
          <b>예시 데이터</b>를 보여드리고 있어요. 증상 대화에서 숨참·통증·혈압을 말하면 여기에 기록돼요.
        </p>
      )}

      {records !== null && (
        <>
          <div className="stat-row">
            {Object.keys(SCALES).map((s) => (
              <StatCard key={s} scale={s} rec={latestOf(s)} />
            ))}
            <div className="stat-card visit">
              <CalendarDays size={20} />
              <div className="stat-label">다음 외래 (예시)</div>
              <div className="stat-value">{demoUser.nextVisit.slice(5).replace('-', '/')}</div>
              <div className="stat-sub">{demoUser.hospital}</div>
            </div>
          </div>

          <section className="card">
            <div className="card-head">
              <h2 className="card-title">변화 추이</h2>
              <div className="seg">
                {Object.entries(SCALES).map(([k, v]) => (
                  <button key={k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>
                    {v.label}
                  </button>
                ))}
              </div>
            </div>
            {series.length === 0 ? (
              <div className="result-empty"><Info size={18} /> 아직 {SCALES[tab].short} 기록이 없어요.</div>
            ) : (
              <div className="chart-wrap">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={series} margin={{ top: 10, right: 16, left: -16, bottom: 0 }}>
                    <CartesianGrid stroke="#E6EBF5" vertical={false} />
                    <XAxis dataKey="date" tick={{ fill: '#6B7689', fontSize: 12 }} axisLine={false} tickLine={false} />
                    <YAxis domain={SCALES[tab].domain} tick={{ fill: '#6B7689', fontSize: 12 }} axisLine={false} tickLine={false} allowDecimals={false} />
                    <Tooltip contentStyle={{ borderRadius: 12, border: '1px solid #E1E7F2' }} formatter={(v) => [`${v} ${tab === 'BP' ? 'mmHg' : ''}`, SCALES[tab].short]} />
                    <Line dataKey="value" stroke="#3B6FE0" strokeWidth={2.5} dot={{ r: 4 }} isAnimationActive={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </section>

          <section className="card">
            <h2 className="card-title">대화 기록에서 추출된 증상</h2>
            {logs.length === 0 ? (
              <div className="result-empty"><Info size={18} /> 아직 기록이 없어요.</div>
            ) : (
              <ul className="log-list">
                {logs.map((l) => (
                  <li key={l.id}>
                    <div className="log-date">{l.date}</div>
                    <div className="log-main">
                      <div className="log-top">
                        <strong>{l.symptom}</strong>
                        <span className="log-score">
                          {l.scale} {scoreText(l.scale, l.prev)} → {scoreText(l.scale, l.score)}
                          {l.scale === 'BP' ? ' mmHg' : ''}
                        </span>
                        <StatusBadge status={l.status ?? statusOf(l.score, l.prev)} />
                      </div>
                      {l.text && <p className="log-text">“{l.text}”</p>}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </div>
  );
}

function StatCard({ scale, rec }) {
  const { short, icon: Icon, unit } = SCALES[scale];
  return (
    <div className="stat-card">
      <div className="stat-top">
        <Icon size={20} />
        {rec && <StatusBadge status={rec.status ?? statusOf(rec.score, rec.prev)} />}
      </div>
      <div className="stat-label">{short}</div>
      <div className="stat-value">
        {rec ? rec.score : '–'} <span>{rec ? unit : ''}</span>
      </div>
      <div className="stat-sub">{rec ? `${rec.date} 기록` : '기록 없음'}</div>
    </div>
  );
}
