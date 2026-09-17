from pydantic import BaseModel, Field


class ActionItemIn(BaseModel):
    title: str = Field(min_length=1, max_length=250)
    timeframe: str = Field(default="THIS WEEK", max_length=20)
    description: str | None = Field(default=None, max_length=2000)
    measurable: str | None = Field(default=None, max_length=250)
