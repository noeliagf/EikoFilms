from pydantic import BaseModel, Field

from app.schemas.title import TitleRead


class HomeSection(BaseModel):
    key: str = Field(
        description="Stable id: continue, watchlist, because:<title id> or popular:<type>"
    )
    title: str
    titles: list[TitleRead]


class HomeRead(BaseModel):
    sections: list[HomeSection] = Field(description="Only sections with titles, in display order")
