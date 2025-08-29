from fastapi import APIRouter, HTTPException, Depends
from typing import List, Optional
from app.models.question import Question, QuestionType, DifficultyLevel
from app.services.question_generator import QuestionGenerator
from app.helpers.database import get_collection
from bson import ObjectId

router = APIRouter(prefix="/questions", tags=["Questions"])

@router.post("/", response_model=Question)
async def create_question(question: Question):
    """Create a new question"""
    try:
        collection = await get_collection("questions")
        
        # Insert question - exclude id field to let MongoDB generate new _id
        result = await collection.insert_one(question.dict(by_alias=True, exclude={"id"}))
        question.id = str(result.inserted_id)
        
        return question
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating question: {str(e)}")

@router.get("/", response_model=List[Question])
async def get_questions(
    topic: Optional[str] = None,
    difficulty: Optional[str] = None,
    question_type: Optional[str] = None,
    skip: int = 0,
    limit: int = 50
):
    """Get questions with optional filtering"""
    try:
        collection = await get_collection("questions")
        
        # Build query
        query = {}
        if topic:
            query["topic"] = topic
        if difficulty:
            query["difficulty"] = difficulty
        if question_type:
            query["question_type"] = question_type
        
        cursor = collection.find(query).skip(skip).limit(limit)
        questions = []
        
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            questions.append(Question(**doc))
        
        return questions
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching questions: {str(e)}")

@router.get("/{question_id}", response_model=Question)
async def get_question(question_id: str):
    """Get a specific question by ID"""
    try:
        collection = await get_collection("questions")
        question_doc = await collection.find_one({"_id": ObjectId(question_id)})
        
        if not question_doc:
            raise HTTPException(status_code=404, detail="Question not found")
        
        question_doc["_id"] = str(question_doc["_id"])
        return Question(**question_doc)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching question: {str(e)}")

@router.put("/{question_id}", response_model=Question)
async def update_question(question_id: str, question_update: Question):
    """Update a question"""
    try:
        collection = await get_collection("questions")
        
        # Check if question exists
        existing = await collection.find_one({"_id": ObjectId(question_id)})
        if not existing:
            raise HTTPException(status_code=404, detail="Question not found")
        
        # Update question
        update_data = question_update.dict(exclude_unset=True, by_alias=True)
        update_data["updated_at"] = question_update.updated_at
        
        result = await collection.update_one(
            {"_id": ObjectId(question_id)},
            {"$set": update_data}
        )
        
        if result.modified_count == 0:
            raise HTTPException(status_code=400, detail="No changes made")
        
        # Return updated question
        updated_doc = await collection.find_one({"_id": ObjectId(question_id)})
        updated_doc["_id"] = str(updated_doc["_id"])
        return Question(**updated_doc)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating question: {str(e)}")

@router.delete("/{question_id}")
async def delete_question(question_id: str):
    """Delete a question"""
    try:
        collection = await get_collection("questions")
        result = await collection.delete_one({"_id": ObjectId(question_id)})
        
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Question not found")
        
        return {"message": "Question deleted successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting question: {str(e)}")

@router.post("/generate")
async def generate_questions(
    topics: List[str],
    difficulty_distribution: dict,
    question_types: Optional[List[str]] = None,
    count: int = 10
):
    """Generate questions using the QuestionGenerator service"""
    try:
        generator = QuestionGenerator()
        
        # Convert string difficulty levels to enum
        difficulty_dist = {}
        for diff, num in difficulty_distribution.items():
            try:
                difficulty_dist[diff] = num
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid difficulty level: {diff}")
        
        # Convert question types to enum
        question_type_enums = []
        if question_types:
            for qt in question_types:
                try:
                    question_type_enums.append(QuestionType(qt))
                except ValueError:
                    raise HTTPException(status_code=400, detail=f"Invalid question type: {qt}")
        
        # Generate questions
        questions = await generator.generate_question_bank(
            topics=topics,
            difficulty_distribution=difficulty_dist,
            question_types=question_type_enums
        )
        
        # Limit to requested count
        questions = questions[:count]
        
        # Save questions to database
        collection = await get_collection("questions")
        saved_questions = []
        
        for question in questions:
            # Exclude id field to let MongoDB generate new _id
            result = await collection.insert_one(question.dict(by_alias=True, exclude={"id"}))
            question.id = str(result.inserted_id)
            saved_questions.append(question)
        
        return {
            "generated_count": len(saved_questions),
            "questions": saved_questions,
            "message": f"Successfully generated {len(saved_questions)} questions"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating questions: {str(e)}")

@router.get("/topics/list")
async def get_available_topics():
    """Get list of all available topics"""
    try:
        collection = await get_collection("questions")
        
        # Get unique topics
        topics = await collection.distinct("topic")
        
        # Get topic statistics
        topic_stats = []
        for topic in topics:
            count = await collection.count_documents({"topic": topic})
            topic_stats.append({
                "topic": topic,
                "question_count": count
            })
        
        return {
            "topics": topic_stats,
            "total_topics": len(topics)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching topics: {str(e)}")

@router.get("/difficulty-stats")
async def get_difficulty_statistics():
    """Get statistics by difficulty level"""
    try:
        collection = await get_collection("questions")
        
        # Count questions by difficulty
        difficulty_counts = {}
        for difficulty in ["Beginner", "Intermediate", "Advanced"]:
            count = await collection.count_documents({"difficulty": difficulty})
            difficulty_counts[difficulty] = count
        
        # Get average points by difficulty
        pipeline = [
            {"$group": {
                "_id": "$difficulty",
                "avg_points": {"$avg": "$points"},
                "total_questions": {"$sum": 1}
            }}
        ]
        
        difficulty_stats = await collection.aggregate(pipeline).to_list(None)
        
        return {
            "difficulty_counts": difficulty_counts,
            "difficulty_statistics": difficulty_stats,
            "total_questions": sum(difficulty_counts.values())
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching difficulty statistics: {str(e)}")

@router.get("/search")
async def search_questions(
    query: str,
    topic: Optional[str] = None,
    difficulty: Optional[str] = None,
    limit: int = 20
):
    """Search questions by text content"""
    try:
        collection = await get_collection("questions")
        
        # Build search query
        search_query = {
            "$text": {"$search": query}
        }
        
        if topic:
            search_query["topic"] = topic
        if difficulty:
            search_query["difficulty"] = difficulty
        
        # Create text index if it doesn't exist (for POC, we'll do basic search)
        # In production, you'd want to create a proper text index
        
        # For POC, do basic regex search
        regex_query = {
            "$or": [
                {"title": {"$regex": query, "$options": "i"}},
                {"content": {"$regex": query, "$options": "i"}},
                {"tags": {"$regex": query, "$options": "i"}}
            ]
        }
        
        if topic:
            regex_query["topic"] = topic
        if difficulty:
            regex_query["difficulty"] = difficulty
        
        cursor = collection.find(regex_query).limit(limit)
        questions = []
        
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            questions.append(Question(**doc))
        
        return {
            "query": query,
            "results": questions,
            "total_results": len(questions),
            "search_filters": {
                "topic": topic,
                "difficulty": difficulty
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error searching questions: {str(e)}")
