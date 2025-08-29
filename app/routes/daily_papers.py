from fastapi import APIRouter, HTTPException, Depends, Response
from typing import List, Optional
from datetime import date
from app.models.daily_paper import DailyPaper
from app.models.student import Student
from app.services.paper_generator import PaperGenerator
from app.services.pdf_generator import PDFGenerator
from app.helpers.database import get_collection
from bson import ObjectId
from datetime import datetime

router = APIRouter(prefix="/daily-papers", tags=["Daily Papers"])

@router.post("/generate/{student_id}")
async def generate_daily_paper(student_id: str):
    """Generate a new daily paper for a student"""
    try:
        # Get student information
        student_collection = await get_collection("students")
        student_doc = await student_collection.find_one({"_id": ObjectId(student_id)})
        
        if not student_doc:
            raise HTTPException(status_code=404, detail="Student not found")
        
        student = Student(**student_doc)
        
        # Get student's recent scores to determine current level and topic scores
        scores_collection = await get_collection("scores")
        recent_scores = await scores_collection.find(
            {"student_id": student_id}
        ).sort("date", -1).limit(1).to_list(1)
        
        # Get last paper date
        papers_collection = await get_collection("daily_papers")
        last_paper = await papers_collection.find(
            {"student_id": student_id}
        ).sort("date", -1).limit(1).to_list(1)
        
        last_paper_date = last_paper[0]["date"] if last_paper else None
        
        # Generate paper
        paper_generator = PaperGenerator()
        
        # For POC, create mock topic scores
        from app.models.score import TopicScore
        mock_topic_scores = [
            TopicScore(
                topic="Arrays",
                current_score=75.0,
                max_score=100.0,
                difficulty_level="Intermediate",
                last_practiced=student.updated_at,
                practice_count=5,
                mastery_level=0.75,
                retention_score=0.8,
                days_since_last_practice=2
            ),
            TopicScore(
                topic="Linked Lists",
                current_score=60.0,
                max_score=100.0,
                difficulty_level="Beginner",
                last_practiced=student.updated_at,
                practice_count=3,
                mastery_level=0.6,
                retention_score=0.7,
                days_since_last_practice=5
            ),
            TopicScore(
                topic="Trees",
                current_score=40.0,
                max_score=100.0,
                difficulty_level="Beginner",
                last_practiced=student.updated_at,
                practice_count=2,
                mastery_level=0.4,
                retention_score=0.5,
                days_since_last_practice=8
            ),
            TopicScore(
                topic="Sorting",
                current_score=80.0,
                max_score=100.0,
                difficulty_level="Intermediate",
                last_practiced=student.updated_at,
                practice_count=6,
                mastery_level=0.8,
                retention_score=0.9,
                days_since_last_practice=1
            )
        ]
        
        daily_paper = await paper_generator.generate_daily_paper(
            student_id=student_id,
            current_level=student.current_level,
            topic_scores=mock_topic_scores,
            last_paper_date=last_paper_date,
            student_daily_hours=student.daily_study_hours
        )
        
        # Save paper to database - exclude id field to let MongoDB generate new _id
        result = await papers_collection.insert_one(daily_paper.dict(by_alias=True, exclude={"id"}))
        daily_paper.id = str(result.inserted_id)
        
        # Get paper insights
        insights = await paper_generator.get_paper_insights(daily_paper)
        
        return {
            "paper": daily_paper,
            "insights": insights,
            "message": "Daily paper generated successfully"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating daily paper: {str(e)}")

@router.get("/{student_id}/today")
async def get_todays_paper(student_id: str):
    """Get today's paper for a student"""
    try:
        collection = await get_collection("daily_papers")
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        
        paper_doc = await collection.find_one({
            "student_id": student_id,
            "date": today,
            "is_active": True
        })
        
        if not paper_doc:
            raise HTTPException(status_code=404, detail="No active paper found for today")
        
        paper_doc["_id"] = str(paper_doc["_id"])
        return DailyPaper(**paper_doc)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching today's paper: {str(e)}")

@router.get("/{student_id}/history")
async def get_paper_history(student_id: str, skip: int = 0, limit: int = 30):
    """Get paper history for a student"""
    try:
        collection = await get_collection("daily_papers")
        cursor = collection.find({"student_id": student_id}).sort("date", -1).skip(skip).limit(limit)
        
        papers = []
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            papers.append(DailyPaper(**doc))
        
        return papers
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching paper history: {str(e)}")

@router.put("/{paper_id}/complete")
async def mark_paper_completed(paper_id: str):
    """Mark a daily paper as completed"""
    try:
        collection = await get_collection("daily_papers")
        
        result = await collection.update_one(
            {"_id": ObjectId(paper_id)},
            {
                "$set": {
                    "is_completed": True,
                    "completed_at": datetime.now(),
                    "updated_at": datetime.now()
                }
            }
        )
        
        if result.modified_count == 0:
            raise HTTPException(status_code=404, detail="Paper not found")
        
        return {"message": "Paper marked as completed"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating paper: {str(e)}")

@router.get("/{paper_id}/questions")
async def get_paper_questions(paper_id: str):
    """Get all questions for a specific paper"""
    try:
        # Get paper
        papers_collection = await get_collection("daily_papers")
        paper_doc = await papers_collection.find_one({"_id": ObjectId(paper_id)})
        
        if not paper_doc:
            raise HTTPException(status_code=404, detail="Paper not found")
        
        # Get questions
        questions_collection = await get_collection("questions")
        questions = []
        
        for question_id in paper_doc["questions"]:
            question_doc = await questions_collection.find_one({"_id": ObjectId(question_id)})
            if question_doc:
                question_doc["_id"] = str(question_doc["_id"])
                questions.append(question_doc)
        
        return {
            "paper_id": paper_id,
            "questions": questions,
            "total_questions": len(questions)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching paper questions: {str(e)}")

@router.get("/{paper_id}/status")
async def get_paper_status(paper_id: str):
    """Get the current status of a paper"""
    try:
        collection = await get_collection("daily_papers")
        paper_doc = await collection.find_one({"_id": ObjectId(paper_id)})
        
        if not paper_doc:
            raise HTTPException(status_code=404, detail="Paper not found")
        
        # Get completion status
        answers_collection = await get_collection("answers")
        total_answers = await answers_collection.count_documents({"daily_paper_id": paper_id})
        
        status = {
            "paper_id": paper_id,
            "is_active": paper_doc["is_active"],
            "is_completed": paper_doc["is_completed"],
            "total_questions": len(paper_doc["questions"]),
            "answers_submitted": total_answers,
            "completion_percentage": (total_answers / len(paper_doc["questions"])) * 100 if paper_doc["questions"] else 0,
            "estimated_time_hours": paper_doc["estimated_time_hours"],
            "total_points": paper_doc["total_points"]
        }
        
        return status
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching paper status: {str(e)}")

@router.get("/{paper_id}/download-pdf")
async def download_paper_pdf(paper_id: str):
    """Download a beautiful PDF of the daily paper questions"""
    try:
        # Get paper
        papers_collection = await get_collection("daily_papers")
        paper_doc = await papers_collection.find_one({"_id": ObjectId(paper_id)})
        
        if not paper_doc:
            raise HTTPException(status_code=404, detail="Paper not found")
        
        # Get student information for the header
        students_collection = await get_collection("students")
        student_doc = await students_collection.find_one({"_id": ObjectId(paper_doc["student_id"])})
        student_name = student_doc.get("name", "Student") if student_doc else "Student"
        
        # Get questions
        questions_collection = await get_collection("questions")
        questions = []
        
        for question_id in paper_doc["questions"]:
            question_doc = await questions_collection.find_one({"_id": ObjectId(question_id)})
            if question_doc:
                question_doc["_id"] = str(question_doc["_id"])
                questions.append(question_doc)
        
        if not questions:
            raise HTTPException(status_code=404, detail="No questions found for this paper")
        
        # Generate PDF
        pdf_generator = PDFGenerator()
        pdf_bytes = pdf_generator.generate_question_paper_pdf(
            paper_data=paper_doc,
            questions=questions,
            student_name=student_name
        )
        
        # Add watermark
        pdf_bytes = pdf_generator.add_watermark(pdf_bytes, "GURU DSA")
        
        # Generate filename
        paper_date = paper_doc.get("date", datetime.now())
        if hasattr(paper_date, 'strftime'):
            date_str = paper_date.strftime('%Y-%m-%d')
        else:
            date_str = datetime.now().strftime('%Y-%m-%d')
        
        filename = f"daily_paper_{date_str}_{student_name.replace(' ', '_')}.pdf"
        
        # Return PDF as downloadable file
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename={filename}",
                "Content-Length": str(len(pdf_bytes))
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating PDF: {str(e)}")
