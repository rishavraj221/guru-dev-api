from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator
from bson import ObjectId

class Topic(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    name: str = Field(..., description="Topic name (e.g., Arrays, Linked Lists)")
    category: str = Field(..., description="Topic category (e.g., Data Structures, Algorithms)")
    difficulty_levels: List[str] = Field(default=["Beginner", "Intermediate", "Advanced"])
    prerequisites: List[str] = Field(default=[], description="Topics that should be mastered first")
    estimated_hours: int = Field(..., description="Estimated hours to master this topic")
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
                "name": "Arrays",
                "category": "Data Structures",
                "difficulty_levels": ["Beginner", "Intermediate", "Advanced"],
                "prerequisites": [],
                "estimated_hours": 8
            }
        }
