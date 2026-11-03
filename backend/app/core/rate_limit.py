import threading
import time

from collections import defaultdict, deque
from fastapi import HTTPException, Request
from .config import get_settings

_WINDOW_SECONDS = 60.0                                  # 요청 횟수를 측정할 슬라이딩 윈도우 시간
_hits: dict[str, deque[float]] = defaultdict(deque)     # 클라이언트(IP)별 요청 시간 저장
_lock = threading.Lock()

def chat_rate_limit(request: Request) -> None:
    limit = get_settings().CHAT_RATE_LIMIT_PER_MINUTE
    client = request.client.host if request.client else "unknown"
    now = time.monotonic()

    with _lock:
        hits = _hits[client]
        # 윈도우를 벗어난 과거 기록 만료 처리
        while hits and now - hits[0] > _WINDOW_SECONDS:
            hits.popleft()
        # 제한 횟수 도달 시 에러 발생
        if len(hits) >= limit:
            retry_after = int(_WINDOW_SECONDS - (now - hits[0])) + 1
            raise HTTPException(
                status_code=429,
                detail="요청이 너무 많습니다. 잠시 후 다시 시도해 주세요.",
                headers={"Retry-After": str(retry_after)},
            )
        # 유효한 요청 시간 기록
        hits.append(now)
