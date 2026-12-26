from pydantic import BaseModel, Field


class AnalyzeIn(BaseModel):
    text: str = Field(min_length=1)


class ReviewIn(BaseModel):
    message_id: str
    rejected: list[int] = []
    added: list[str] = []


class RestoreIn(BaseModel):
    response: str
