from typing import Optional

from sqlmodel import Field, SQLModel


class TopicPreference(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    student_id: str = Field(index=True)

    topic_name: str = Field(index=True)

    deleted: bool = Field(default=False)