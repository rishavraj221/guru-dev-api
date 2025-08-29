from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator
from bson import ObjectId

class Answer(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    student_id: str = Field(..., description="Student who submitted the answer")
    question_id: str = Field(..., description="Question being answered")
    daily_paper_id: str = Field(..., description="Daily paper this answer belongs to")
    
    # Answer content
    content: str = Field(..., description="Student's answer content")
    submitted_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Evaluation results
    is_evaluated: bool = Field(default=False, description="Whether answer has been evaluated")
    score: Optional[float] = Field(default=None, description="Score received for this answer")
    max_score: Optional[float] = Field(default=None, description="Maximum possible score")
    feedback: Optional[str] = Field(default=None, description="Feedback from guru")
    evaluation_details: Optional[Dict[str, Any]] = Field(default=None, description="Detailed evaluation breakdown")
    
    # Time tracking
    time_taken_minutes: Optional[int] = Field(default=None, description="Time taken to solve")
    
    @field_validator('id', mode='before')
    @classmethod
    def validate_id(cls, v):
        if isinstance(v, ObjectId):
            return str(v)
        return v
    
    class Config:
        populate_by_name = True
        json_encoders = {ObjectId: str}
        schema_extra = {
            "example": {
                "student_id": "student123",
                "question_id": "question456",
                "daily_paper_id": "paper789",
                "content": "def reverse_array(arr):\n    left, right = 0, len(arr)-1\n    while left < right:\n        arr[left], arr[right] = arr[right], arr[left]\n        left += 1\n        right -= 1\n    return arr"
            }
        }
