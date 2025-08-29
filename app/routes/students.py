from fastapi import APIRouter, HTTPException, Depends
from typing import List, Optional
from datetime import datetime
from app.models.student import Student
from app.helpers.database import get_collection
from bson import ObjectId

router = APIRouter(prefix="/students", tags=["Students"])

@router.post("/", response_model=Student)
async def create_student(student: Student):
    """Create a new student"""
    try:
        collection = await get_collection("students")
        
        # Check if username already exists
        existing = await collection.find_one({"username": student.username})
        if existing:
            raise HTTPException(status_code=400, detail="Username already exists")
        
        # Check if email already exists
        existing = await collection.find_one({"email": student.email})
        if existing:
            raise HTTPException(status_code=400, detail="Email already exists")
        
        # Insert student - exclude id field to let MongoDB generate new _id
        result = await collection.insert_one(student.dict(by_alias=True, exclude={"id"}))
        student.id = str(result.inserted_id)
        
        return student
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating student: {str(e)}")

@router.get("/", response_model=List[Student])
async def get_students(skip: int = 0, limit: int = 100):
    """Get all students with pagination"""
    try:
        collection = await get_collection("students")
        cursor = collection.find().skip(skip).limit(limit)
        students = []
        
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            students.append(Student(**doc))
        
        return students
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching students: {str(e)}")

@router.get("/{student_id}", response_model=Student)
async def get_student(student_id: str):
    """Get a specific student by ID"""
    try:
        collection = await get_collection("students")
        student_doc = await collection.find_one({"_id": ObjectId(student_id)})
        
        if not student_doc:
            raise HTTPException(status_code=404, detail="Student not found")
        
        student_doc["_id"] = str(student_doc["_id"])
        return Student(**student_doc)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching student: {str(e)}")

@router.put("/{student_id}", response_model=Student)
async def update_student(student_id: str, student_update: dict):
    """Update a student"""
    try:
        collection = await get_collection("students")
        
        # Check if student exists
        existing = await collection.find_one({"_id": ObjectId(student_id)})
        if not existing:
            raise HTTPException(status_code=404, detail="Student not found")
        
        # Update student
        update_data = student_update
        update_data["updated_at"] = datetime.now()
        
        result = await collection.update_one(
            {"_id": ObjectId(student_id)},
            {"$set": update_data}
        )
        
        if result.modified_count == 0:
            raise HTTPException(status_code=400, detail="No changes made")
        
        # Return updated student
        updated_doc = await collection.find_one({"_id": ObjectId(student_id)})
        updated_doc["_id"] = str(updated_doc["_id"])
        return Student(**updated_doc)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating student: {str(e)}")

@router.delete("/{student_id}")
async def delete_student(student_id: str):
    """Delete a student"""
    try:
        collection = await get_collection("students")
        result = await collection.delete_one({"_id": ObjectId(student_id)})
        
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Student not found")
        
        return {"message": "Student deleted successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting student: {str(e)}")

@router.get("/{student_id}/profile")
async def get_student_profile(student_id: str):
    """Get student profile with learning preferences"""
    try:
        collection = await get_collection("students")
        student_doc = await collection.find_one({"_id": ObjectId(student_id)})
        
        if not student_doc:
            raise HTTPException(status_code=404, detail="Student not found")
        
        return {
            "id": str(student_doc["_id"]),
            "name": student_doc["name"],
            "username": student_doc["username"],
            "current_level": student_doc.get("current_level", "Beginner"),
            "preferred_difficulty": student_doc.get("preferred_difficulty", "Beginner"),
            "daily_study_hours": student_doc.get("daily_study_hours", 4),
            "preferred_topics": student_doc.get("preferred_topics", []),
            "total_score": student_doc.get("total_score", 0.0),
            "streak_days": student_doc.get("streak_days", 0)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching student profile: {str(e)}")
