
from pydantic import BaseModel, Field, model_validator


class AcademicRecordCreate(BaseModel):
    semester: int = Field(ge=1, le=12)
    subject: str = Field(min_length=1, max_length=150)
    marks: float = Field(ge=0)
    max_marks: float = Field(gt=0)
    attendance: float | None = Field(default=None, ge=0, le=100)

    @model_validator(mode="after")
    def validate_marks(self):
        if self.marks > self.max_marks:
            raise ValueError("Marks obtained cannot exceed maximum marks.")
        return self
