from fastapi import APIRouter, HTTPException, Depends
from typing import List, Optional
from app.models.answer import Answer
from app.models.question import Question
from app.services.answer_evaluator import AnswerEvaluator
from app.services.score_manager import ScoreManager
from app.helpers.database import get_collection
from bson import ObjectId
from datetime import datetime

router = APIRouter(prefix="/answers", tags=["Answers"])

@router.post("/", response_model=Answer)
async def submit_answer(answer: Answer):
    """Submit an answer for evaluation"""
    try:
        collection = await get_collection("answers")
        
        # Validate that the question exists
        questions_collection = await get_collection("questions")
        question_doc = await questions_collection.find_one({"_id": ObjectId(answer.question_id)})
        
        if not question_doc:
            raise HTTPException(status_code=404, detail="Question not found")
        
        # Validate that the daily paper exists
        papers_collection = await get_collection("daily_papers")
        paper_doc = await papers_collection.find_one({"_id": ObjectId(answer.daily_paper_id)})
        
        if not paper_doc:
            raise HTTPException(status_code=404, detail="Daily paper not found")
        
        # Insert answer - exclude id field to let MongoDB generate new _id
        result = await collection.insert_one(answer.dict(by_alias=True, exclude={"id"}))
        answer.id = str(result.inserted_id)
        
        return answer
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error submitting answer: {str(e)}")

@router.post("/{answer_id}/evaluate")
async def evaluate_answer(answer_id: str):
    """Evaluate a submitted answer"""
    try:
        # Get answer
        answers_collection = await get_collection("answers")
        answer_doc = await answers_collection.find_one({"_id": ObjectId(answer_id)})
        
        if not answer_doc:
            raise HTTPException(status_code=404, detail="Answer not found")
        
        answer = Answer(**answer_doc)
        
        # Get question
        questions_collection = await get_collection("questions")
        question_doc = await questions_collection.find_one({"_id": ObjectId(answer.question_id)})
        
        if not question_doc:
            raise HTTPException(status_code=404, detail="Question not found")
        
        question = Question(**question_doc)
        
        # Evaluate answer
        evaluator = AnswerEvaluator()
        evaluation_result = await evaluator.evaluate_answer(answer, question)
        
        # Update answer with evaluation results
        update_data = {
            "is_evaluated": True,
            "score": evaluation_result["score"],
            "max_score": evaluation_result["max_score"],
            "feedback": evaluation_result["feedback"],
            "evaluation_details": evaluation_result["evaluation_details"],
            "updated_at": datetime.now()
        }
        
        result = await answers_collection.update_one(
            {"_id": ObjectId(answer_id)},
            {"$set": update_data}
        )
        
        if result.modified_count == 0:
            raise HTTPException(status_code=400, detail="Failed to update answer")
        
        return {
            "answer_id": answer_id,
            "evaluation": evaluation_result,
            "message": "Answer evaluated successfully"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error evaluating answer: {str(e)}")

@router.get("/{answer_id}", response_model=Answer)
async def get_answer(answer_id: str):
    """Get a specific answer by ID"""
    try:
        collection = await get_collection("answers")
        answer_doc = await collection.find_one({"_id": ObjectId(answer_id)})
        
        if not answer_doc:
            raise HTTPException(status_code=404, detail="Answer not found")
        
        answer_doc["_id"] = str(answer_doc["_id"])
        return Answer(**answer_doc)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching answer: {str(e)}")

@router.get("/paper/{paper_id}")
async def get_paper_answers(paper_id: str, student_id: Optional[str] = None):
    """Get all answers for a specific daily paper"""
    try:
        collection = await get_collection("answers")
        
        # Build query
        query = {"daily_paper_id": paper_id}
        if student_id:
            query["student_id"] = student_id
        
        cursor = collection.find(query)
        answers = []
        
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            answers.append(Answer(**doc))
        
        return {
            "paper_id": paper_id,
            "student_id": student_id,
            "answers": answers,
            "total_answers": len(answers)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching paper answers: {str(e)}")

@router.get("/student/{student_id}/recent")
async def get_recent_answers(student_id: str, limit: int = 20):
    """Get recent answers for a student"""
    try:
        collection = await get_collection("answers")
        cursor = collection.find({"student_id": student_id}).sort("submitted_at", -1).limit(limit)
        
        answers = []
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            answers.append(Answer(**doc))
        
        return {
            "student_id": student_id,
            "answers": answers,
            "total_answers": len(answers)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching recent answers: {str(e)}")

@router.put("/{answer_id}")
async def update_answer(answer_id: str, answer_update: Answer):
    """Update an answer (e.g., for corrections)"""
    try:
        collection = await get_collection("answers")
        
        # Check if answer exists
        existing = await collection.find_one({"_id": ObjectId(answer_id)})
        if not existing:
            raise HTTPException(status_code=404, detail="Answer not found")
        
        # Update answer
        update_data = answer_update.dict(exclude_unset=True, by_alias=True)
        update_data["updated_at"] = datetime.now()
        
        # Reset evaluation if content changed
        if "content" in update_data and update_data["content"] != existing.get("content"):
            update_data["is_evaluated"] = False
            update_data["score"] = None
            update_data["feedback"] = None
            update_data["evaluation_details"] = None
        
        result = await collection.update_one(
            {"_id": ObjectId(answer_id)},
            {"$set": update_data}
        )
        
        if result.modified_count == 0:
            raise HTTPException(status_code=400, detail="No changes made")
        
        return {"message": "Answer updated successfully"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating answer: {str(e)}")

@router.delete("/{answer_id}")
async def delete_answer(answer_id: str):
    """Delete an answer"""
    try:
        collection = await get_collection("answers")
        result = await collection.delete_one({"_id": ObjectId(answer_id)})
        
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Answer not found")
        
        return {"message": "Answer deleted successfully"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting answer: {str(e)}")

@router.post("/batch-evaluate/{paper_id}")
async def batch_evaluate_paper_answers(paper_id: str):
    """Evaluate all answers for a specific paper"""
    try:
        # Get all unevaluated answers for the paper
        answers_collection = await get_collection("answers")
        unevaluated_answers = await answers_collection.find({
            "daily_paper_id": paper_id,
            "is_evaluated": False
        }).to_list(None)
        
        if not unevaluated_answers:
            return {"message": "No unevaluated answers found for this paper"}
        
        # Evaluate each answer
        evaluator = AnswerEvaluator()
        evaluation_results = []
        
        for answer_doc in unevaluated_answers:
            answer = Answer(**answer_doc)
            
            # Get question
            questions_collection = await get_collection("questions")
            question_doc = await questions_collection.find_one({"_id": ObjectId(answer.question_id)})
            
            if question_doc:
                question = Question(**question_doc)
                evaluation_result = await evaluator.evaluate_answer(answer, question)
                
                # Update answer
                update_data = {
                    "is_evaluated": True,
                    "score": evaluation_result["score"],
                    "max_score": evaluation_result["max_score"],
                    "feedback": evaluation_result["feedback"],
                    "evaluation_details": evaluation_result["evaluation_details"],
                    "updated_at": datetime.now()
                }
                
                await answers_collection.update_one(
                    {"_id": answer_doc["_id"]},
                    {"$set": update_data}
                )
                
                evaluation_results.append({
                    "answer_id": str(answer_doc["_id"]),
                    "evaluation": evaluation_result
                })
        
        return {
            "paper_id": paper_id,
            "evaluated_count": len(evaluation_results),
            "evaluation_results": evaluation_results,
            "message": f"Batch evaluation completed for {len(evaluation_results)} answers"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error in batch evaluation: {str(e)}")
