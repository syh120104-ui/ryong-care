import { TrendingDown, TrendingUp, Minus, Sparkles } from 'lucide-react';

const MAP = {
  호전: { cls: 'good', Icon: TrendingDown },
  악화: { cls: 'bad', Icon: TrendingUp },
  유지: { cls: 'neutral', Icon: Minus },
  '첫 기록': { cls: 'first', Icon: Sparkles }, // 직전 점수가 없을 때 (백엔드 assess_symptom_progression)
};

export default function StatusBadge({ status }) {
  const { cls, Icon } = MAP[status] ?? MAP['유지'];
  return (
    <span className={`badge badge-${cls}`}>
      <Icon size={14} strokeWidth={2.2} />
      {status}
    </span>
  );
}
