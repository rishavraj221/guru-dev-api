from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator
from bson import ObjectId
from enum import Enum

class QuestionType(str, Enum):
    MULTIPLE_CHOICE = "multiple_choice"
    SINGLE_CHOICE = "single_choice"
    ESSAY = "essay"
    CODE = "code"
    ONE_WORD = "one_word"
    TRUE_FALSE = "true_false"

class DifficultyLevel(str, Enum):
    BEGINNER = "Beginner"
    INTERMEDIATE = "Intermediate"
    ADVANCED = "Advanced"

class Question(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    title: str = Field(..., description="Question title/statement")
    content: str = Field(..., description="Question content")
    question_type: QuestionType = Field(..., description="Type of question")
    difficulty: DifficultyLevel = Field(..., description="Difficulty level")
    topic: str = Field(..., description="Topic this question belongs to")
    category: str = Field(..., description="Category of the question")
    
    # Question-specific fields
    options: Optional[List[str]] = Field(default=None, description="For MCQ/SCQ questions")
    correct_answer: Optional[str] = Field(default=None, description="Correct answer for MCQ/SCQ")
    correct_answers: Optional[List[str]] = Field(default=None, description="For multiple correct answers")
    expected_keywords: Optional[List[str]] = Field(default=None, description="Keywords expected in essay/code answers")
    expected_time_minutes: int = Field(..., description="Expected time to solve in minutes")
    points: int = Field(..., description="Points for this question")
    
    # Metadata
    tags: List[str] = Field(default=[], description="Additional tags")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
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
                "title": "Reverse an Array",
                "content": "Write a function to reverse an array in-place without using extra space.",
                "question_type": "code",
                "difficulty": "Beginner",
                "topic": "Arrays",
                "category": "Data Structures",
                "expected_time_minutes": 15,
                "points": 10,
                "expected_keywords": ["in-place", "two-pointer", "swap"]
            }
        }
