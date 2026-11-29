import { useState } from 'react';
import {
  Search, CheckCircle2, AlertTriangle, XCircle, HelpCircle, Pill, FileText, Loader2, Info,
} from 'lucide-react';
import PageHeader from '../components/PageHeader';
import { demoUser, recentDrugSearches } from '../data/mock';
import { checkDrug } from '../api/client';

const LEVEL = {
  safe: { cls: 'safe', Icon: CheckCircle2 },
  caution: { cls: 'caution', Icon: AlertTriangle },
  danger: { cls: 'danger', Icon: XCircle },
  unknown: { cls: 'unknown', Icon: HelpCircle }, // 식약처 API를 못 불러온 경우 (안전으로 처리하지 않음)
};

const STEPS = ['약품명 조회', '성분 확인', 'DUR 병용금기·노인주의', '주의사항 조회'];

// 내 정보(현재는 데모 사용자)의 복용 약·나이·질환을 함께 보내 검토
const checkOptions = () => ({
  current: demoUser.medications.map((m) => m.ingredient),
  age: demoUser.age,
  conditions: demoUser.conditions.map((c) => c.name.replace(/\(.*\)/, '').trim()),
});

export default function DrugCheckPage() {
  const [query, setQuery] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  async function run(name) {
    const q = name.trim();
    if (!q) return;
    setQuery(q);
    // 한 글자 검색은 엉뚱한 약이 골라질 수 있어서 막는다 (예: '판' → 판콜에이)
    if (q.length < 2) {
      setResult({ tooShort: true });
      return;
    }
    setLoading(true);
    setResult(null);
    const r = await checkDrug(q, checkOptions());
    setResult(r);
    setLoading(false);
  }

  return (
    <div className="page">
      <PageHeader
        title="일반의약품 병용 검토"
        subtitle="새로 먹으려는 약이 지금 복용 중인 약과 함께 먹어도 되는지 확인해요"
      />

      <div className="grid-2">
        <section className="card">
          <form
            className="search-box"
            onSubmit={(e) => {
              e.preventDefault();
              run(query);
            }}
          >
            <Search size={20} />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="약 이름을 입력하세요 (예: 타이레놀)"
            />
            <button className="btn-primary" type="submit">검토하기</button>
          </form>

          <div className="recent">
            <span>최근 검색</span>
            {recentDrugSearches.map((d) => (
              <button key={d} className="chip small" onClick={() => run(d)}>
                {d}
              </button>
            ))}
          </div>

          <div className="pipeline">
            {STEPS.map((s, i) => (
              <div key={s} className={`step ${loading ? 'active' : result && !result.notFound && !result.tooShort ? 'done' : ''}`}>
                <div className="step-num">{i + 1}</div>
                <span>{s}</span>
              </div>
            ))}
          </div>

          {loading && (
            <div className="result-loading">
              <Loader2 className="spin" size={22} /> 식약처 DUR 데이터를 확인하고 있어요…
            </div>
          )}

          {result?.tooShort && (
            <div className="result-empty">
              <Info size={20} /> 약 이름을 2글자 이상 입력해 주세요.
            </div>
          )}

          {result?.notFound && (
            <div className="result-empty">
              <Info size={20} />
              '{result.query}'에 대한 정보를 찾지 못했어요. 약 이름을 다시 확인해 주세요.
            </div>
          )}

          {result && !result.notFound && !result.tooShort && <DrugResult r={result} />}

          {!loading && !result && (
            <div className="result-empty">
              <Pill size={20} /> 약 이름을 검색하면 결과가 여기에 표시돼요.
            </div>
          )}
        </section>

        <section className="card">
          <h2 className="card-title">현재 복용 중인 약</h2>
          <ul className="med-list">
            {demoUser.medications.map((m) => (
              <li key={m.code}>
                <div className="med-icon"><Pill size={18} /></div>
                <div>
                  <div className="med-name">{m.name}</div>
                  <div className="med-sub">{m.ingredient} · {m.dose}</div>
                </div>
              </li>
            ))}
          </ul>
          <p className="hint">
            <Info size={14} /> 복용 약은 '내 정보'에서 수정할 수 있어요.
          </p>
        </section>
      </div>
    </div>
  );
}

function DrugResult({ r }) {
  const { cls, Icon } = LEVEL[r.level] ?? LEVEL.unknown;
  return (
    <div className={`drug-result ${cls}`}>
      <div className="drug-result-head">
        <Icon size={28} />
        <div>
          <div className="drug-level">{r.title}</div>
          <div className="drug-product">
            {r.product ?? r.query}
            {r.ingredient && <span> · {r.ingredient}</span>}
          </div>
        </div>
      </div>
      <p className="drug-summary">{r.summary}</p>
      <ul className="caution-list">
        {(r.cautions ?? []).map((c) => (
          <li key={c}>{c}</li>
        ))}
      </ul>
      {r.candidates?.length > 0 && (
        <p className="hint">
          <Info size={14} /> 찾는 약이 아니면 정확한 제품명으로 다시 검색하세요: {r.candidates.slice(0, 3).join(', ')}
        </p>
      )}
      {r.sources?.length > 0 && (
        <div className="sources">
          <FileText size={14} /> 근거: {r.sources.join(' · ')}
        </div>
      )}
    </div>
  );
}
