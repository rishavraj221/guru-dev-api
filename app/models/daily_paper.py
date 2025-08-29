from datetime import datetime
from typing import List, Optional, Dict
from pydantic import BaseModel, Field, field_validator
from bson import ObjectId

class DailyPaper(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    date: datetime = Field(..., description="Date for this paper")
    student_id: str = Field(..., description="Student this paper is generated for")
    
    # Paper content
    questions: List[str] = Field(..., description="List of question IDs in this paper")
    total_points: int = Field(..., description="Total points available")
    estimated_time_hours: float = Field(..., description="Estimated time to complete")
    
    # Difficulty distribution
    difficulty_distribution: Dict[str, int] = Field(..., description="Number of questions per difficulty level")
    topic_distribution: Dict[str, int] = Field(..., description="Number of questions per topic")
    
    # Paper status
    is_active: bool = Field(default=True, description="Whether paper is currently active")
    is_completed: bool = Field(default=False, description="Whether student completed the paper")
    completed_at: Optional[datetime] = Field(default=None, description="When paper was completed")
    
    # Generation metadata
    generation_reason: str = Field(..., description="Why this paper was generated (new topic, revision, etc.)")
    focus_topics: List[str] = Field(default=[], description="Topics to focus on in this paper")
    revision_topics: List[str] = Field(default=[], description="Topics being revised")
    
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    
    @field_validator('id', mode='before')
    @classmethod
    def validate_id(cls, v):
        if isinstance(v, ObjectId):
            return str(v)
        return v
    
    class Config:
        populate_by_name = True
        json_encoders = {ObjectId: str}
        json_schema_extra = {
            "example": {
                "date": "2024-01-15T00:00:00Z",
                "student_id": "student123",
                "questions": ["q1", "q2", "q3"],
                "total_points": 30,
                "estimated_time_hours": 4.0,
                "difficulty_distribution": {"Beginner": 2, "Intermediate": 1},
                "topic_distribution": {"Arrays": 2, "Linked Lists": 1},
                "generation_reason": "New topic introduction",
                "focus_topics": ["Arrays"]
            }
        }
