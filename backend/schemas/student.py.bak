from pydantic import BaseModel, Field


class StudentCreate(BaseModel):
    student_id: str = Field(min_length=1, max_length=50)
    student_name: str = Field(min_length=1, max_length=150)
    department: str | None = None
    semester: int | None = Field(default=None, ge=1, le=12)
    email: str | None = None
