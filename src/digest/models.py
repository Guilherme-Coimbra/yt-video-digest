"""Domain models shared by all layers."""

from datetime import datetime

from pydantic import BaseModel, Field


class Video(BaseModel):
    id: str
    title: str
    channel: str
    published_at: datetime
    duration_s: int
    live: bool = False  # live now or scheduled, so it cannot be processed yet

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.id}"


class Moment(BaseModel):
    timestamp: str = Field(description="MM:SS or H:MM:SS")
    label: str

    @property
    def seconds(self) -> int:
        total = 0
        for part in self.timestamp.split(":"):
            total = total * 60 + int(part)
        return total


class Notes(BaseModel):
    """The content of a talk. This is also the response schema given to the model."""

    speaker: str = Field(description="Name, role and company as stated")
    problem: str = Field(description="The problem as the speaker describes it")
    thesis: str = Field(description="The main claim as the speaker states it")
    architecture: list[str] = Field(description="Architecture and technical mechanisms in the talk")
    tradeoffs: list[str] = Field(description="Trade-offs and constraints that the speaker states")
    lessons: list[str] = Field(description="Failures and lessons that the speaker reports")
    numbers: list[str] = Field(description="Numbers said aloud or in slide titles, with what they count")
    key_moments: list[Moment]
    slides: list[Moment] = Field(description="Slides with charts, tables or dense figures")
    references: list[str] = Field(description="Tools, links, papers and people shown or named")
    topics: list[str] = Field(description="3 to 6 short topic tags")


class Digest(BaseModel):
    video: Video
    notes: Notes
    model: str
