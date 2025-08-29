from datetime import datetime
from typing import List, Optional, Dict, Union
from pydantic import BaseModel, Field, EmailStr, field_validator
from bson import ObjectId

class Student(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    name: str = Field(..., description="Student's full name")
    email: EmailStr = Field(..., description="Student's email address")
    username: str = Field(..., description="Unique username")
    
    # Learning preferences
    preferred_difficulty: str = Field(default="Beginner", description="Preferred starting difficulty")
    daily_study_hours: int = Field(default=4, description="Daily study hours available")
    preferred_topics: List[str] = Field(default=[], description="Topics student wants to focus on")
    
    # Progress tracking
    current_level: str = Field(default="Beginner", description="Current difficulty level")
    total_score: float = Field(default=0.0, description="Overall cumulative score")
    streak_days: int = Field(default=0, description="Consecutive days of practice")
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_active: datetime = Field(default_factory=datetime.utcnow)
    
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
                "name": "John Doe",
                "email": "john@example.com",
                "username": "johndoe",
                "preferred_difficulty": "Beginner",
                "daily_study_hours": 4,
                "preferred_topics": ["Arrays", "Linked Lists"]
            }
        }
