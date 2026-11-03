from datetime import datetime
from typing import Annotated, List, Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, StringConstraints

# chat_sessions.session_key 가 VARCHAR(100)
SessionId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Message = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Assessment(BaseModel):
    symptom: str
    scale: str
    score: int
    prev: int
    status: str


class ChatRequest(BaseModel):
    # 기존 session_id 와 camelCase sessionId 를 모두 허용
    session_id: SessionId = Field(validation_alias=AliasChoices("session_id", "sessionId"))
    message: Message

    model_config = ConfigDict(populate_by_name=True)


class ChatResponse(BaseModel):
    text: str
    assessment: Optional[Assessment] = None
    sources: List[str] = Field(default_factory=list)
    followUp: List[str] = Field(default_factory=list)
    emergency: bool = False


class ChatHistoryItem(BaseModel):
    id: int
    sender: str
    text: str
    assessment: Optional[Assessment] = None
    sources: List[str] = Field(default_factory=list)
    followUp: List[str] = Field(default_factory=list)
    emergency: bool = False
    createdAt: Optional[datetime] = None
