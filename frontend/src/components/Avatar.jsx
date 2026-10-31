// 챗봇 '룡이' 아바타 (단순 원형 + 이니셜)
export default function Avatar({ size = 36 }) {
  return (
    <div className="bot-avatar" style={{ width: size, height: size, fontSize: size * 0.42 }}>
      룡
    </div>
  );
}
