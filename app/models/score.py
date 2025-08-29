from datetime import datetime
from typing import List, Optional, Dict
from pydantic import BaseModel, Field, field_validator
from bson import ObjectId

class TopicScore(BaseModel):
    topic: str = Field(..., description="Topic name")
    current_score: float = Field(..., description="Current score for this topic")
    max_score: float = Field(default=100.0, description="Maximum possible score")
    difficulty_level: str = Field(..., description="Current difficulty level for this topic")
    last_practiced: datetime = Field(..., description="When this topic was last practiced")
    practice_count: int = Field(default=0, description="Number of times practiced")
    mastery_level: float = Field(default=0.0, description="Mastery level (0-1)")
    
    # Forgetting curve data
    retention_score: float = Field(default=1.0, description="Retention based on forgetting curve")
    days_since_last_practice: int = Field(default=0, description="Days since last practice")

class Score(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    student_id: str = Field(..., description="Student this score belongs to")
    date: datetime = Field(..., description="Date of this score record")
    
    # Overall scores
    daily_score: float = Field(..., description="Score for this specific day")
    cumulative_score: float = Field(..., description="Total cumulative score")
    
    # Topic-specific scores
    topic_scores: List[TopicScore] = Field(..., description="Scores for each topic")
    
    # Performance metrics
    questions_attempted: int = Field(..., description="Number of questions attempted")
    questions_correct: int = Field(..., description="Number of questions answered correctly")
    accuracy_rate: float = Field(..., description="Accuracy percentage")
    time_efficiency: float = Field(default=1.0, description="Time efficiency score")
    
    # Daily paper reference
    daily_paper_id: str = Field(..., description="Daily paper this score is for")
    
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
                "student_id": "student123",
                "date": "2024-01-15T00:00:00Z",
                "daily_score": 85.0,
                "cumulative_score": 425.0,
                "topic_scores": [
                    {
                        "topic": "Arrays",
                        "current_score": 85.0,
                        "difficulty_level": "Intermediate",
                        "last_practiced": "2024-01-15T10:00:00Z",
                        "practice_count": 5
                    }
                ],
                "questions_attempted": 8,
                "questions_correct": 7,
                "accuracy_rate": 87.5,
                "daily_paper_id": "paper123"
            }
        }
