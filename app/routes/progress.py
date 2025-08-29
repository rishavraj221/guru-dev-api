from fastapi import APIRouter, HTTPException, Depends
from typing import List, Optional, Dict, Any
from datetime import date, datetime, timedelta
from app.models.score import Score, TopicScore
from app.services.score_manager import ScoreManager
from app.helpers.database import get_collection
from bson import ObjectId

router = APIRouter(prefix="/progress", tags=["Progress Tracking"])

@router.get("/{student_id}/summary")
async def get_student_progress_summary(student_id: str):
    """Get comprehensive progress summary for a student"""
    try:
        score_manager = ScoreManager()
        summary = await score_manager.get_student_progress_summary(student_id)
        return summary
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching progress summary: {str(e)}")

@router.get("/{student_id}/scores")
async def get_student_scores(
    student_id: str, 
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    limit: int = 30
):
    """Get student scores with optional date filtering"""
    try:
        collection = await get_collection("scores")
        
        # Build query
        query = {"student_id": student_id}
        if start_date or end_date:
            date_query = {}
            if start_date:
                date_query["$gte"] = start_date
            if end_date:
                date_query["$lte"] = end_date
            query["date"] = date_query
        
        cursor = collection.find(query).sort("date", -1).limit(limit)
        scores = []
        
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            scores.append(Score(**doc))
        
        return {
            "student_id": student_id,
            "scores": scores,
            "total_scores": len(scores),
            "date_range": {
                "start": start_date.isoformat() if start_date else None,
                "end": end_date.isoformat() if end_date else None
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching student scores: {str(e)}")

@router.get("/{student_id}/topic-analysis")
async def get_topic_analysis(student_id: str, topic: Optional[str] = None):
    """Get detailed analysis of student performance by topic"""
    try:
        collection = await get_collection("scores")
        
        # Get recent scores for the student
        recent_scores = await collection.find(
            {"student_id": student_id}
        ).sort("date", -1).limit(10).to_list(None)
        
        if not recent_scores:
            return {"message": "No scores found for this student"}
        
        # Analyze topic performance
        topic_analysis = {}
        
        for score_doc in recent_scores:
            score = Score(**score_doc)
            
            for topic_score in score.topic_scores:
                if topic and topic_score.topic != topic:
                    continue
                
                if topic_score.topic not in topic_analysis:
                    topic_analysis[topic_score.topic] = {
                        "topic": topic_score.topic,
                        "scores": [],
                        "difficulty_progression": [],
                        "mastery_trend": [],
                        "last_practiced": topic_score.last_practiced,
                        "total_practice_count": topic_score.practice_count
                    }
                
                topic_analysis[topic_score.topic]["scores"].append(topic_score.current_score)
                topic_analysis[topic_score.topic]["difficulty_progression"].append(topic_score.difficulty_level)
                topic_analysis[topic_score.topic]["mastery_trend"].append(topic_score.mastery_level)
        
        # Calculate statistics for each topic
        for topic_name, analysis in topic_analysis.items():
            scores = analysis["scores"]
            if scores:
                analysis["average_score"] = sum(scores) / len(scores)
                analysis["highest_score"] = max(scores)
                analysis["lowest_score"] = min(scores)
                analysis["score_trend"] = "improving" if len(scores) > 1 and scores[0] > scores[-1] else "stable"
                
                # Calculate mastery trend
                mastery_trend = analysis["mastery_trend"]
                if len(mastery_trend) > 1:
                    analysis["mastery_trend_direction"] = "improving" if mastery_trend[0] > mastery_trend[-1] else "stable"
                else:
                    analysis["mastery_trend_direction"] = "insufficient_data"
        
        return {
            "student_id": student_id,
            "topic_analysis": topic_analysis,
            "analysis_period": "Last 10 practice sessions"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing topic performance: {str(e)}")

@router.get("/{student_id}/forgetting-curve")
async def get_forgetting_curve_analysis(student_id: str, topic: Optional[str] = None):
    """Get forgetting curve analysis for student's topics"""
    try:
        score_manager = ScoreManager()
        collection = await get_collection("scores")
        
        # Get recent scores
        recent_scores = await collection.find(
            {"student_id": student_id}
        ).sort("date", -1).limit(5).to_list(None)
        
        if not recent_scores:
            return {"message": "No scores found for this student"}
        
        # Analyze forgetting curve for topics
        forgetting_analysis = {}
        
        for score_doc in recent_scores:
            score = Score(**score_doc)
            
            for topic_score in score.topic_scores:
                if topic and topic_score.topic != topic:
                    continue
                
                if topic_score.topic not in forgetting_analysis:
                    forgetting_analysis[topic_score.topic] = {
                        "topic": topic_score.topic,
                        "current_retention": 0.0,
                        "decayed_score": 0.0,
                        "days_since_practice": topic_score.days_since_last_practice,
                        "retention_trend": []
                    }
                
                # Calculate current retention
                retention = await score_manager.apply_forgetting_curve(topic_score)
                decayed_score = await score_manager.calculate_decayed_score(topic_score)
                
                forgetting_analysis[topic_score.topic]["current_retention"] = retention
                forgetting_analysis[topic_score.topic]["decayed_score"] = decayed_score
                forgetting_analysis[topic_score.topic]["retention_trend"].append({
                    "date": score.date.isoformat(),
                    "retention": retention,
                    "decayed_score": decayed_score
                })
        
        return {
            "student_id": student_id,
            "forgetting_curve_analysis": forgetting_analysis,
            "analysis_note": "Retention scores below 0.6 indicate need for revision"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing forgetting curve: {str(e)}")

@router.get("/{student_id}/recommendations")
async def get_learning_recommendations(student_id: str):
    """Get personalized learning recommendations for a student"""
    try:
        score_manager = ScoreManager()
        collection = await get_collection("scores")
        
        # Get recent scores
        recent_scores = await collection.find(
            {"student_id": student_id}
        ).sort("date", -1).limit(3).to_list(None)
        
        if not recent_scores:
            return {"message": "No scores found for this student"}
        
        # Get latest score
        latest_score = Score(**recent_scores[0])
        
        # Get topics needing revision
        revision_topics = await score_manager.get_revision_priority_topics(
            latest_score.topic_scores
        )
        
        # Get difficulty adjustment recommendations
        difficulty_recommendations = []
        for topic_score in latest_score.topic_scores:
            new_difficulty, action = await score_manager.determine_difficulty_adjustment(
                topic_score, [topic_score.mastery_level]
            )
            
            if action != "maintain":
                difficulty_recommendations.append({
                    "topic": topic_score.topic,
                    "current_difficulty": topic_score.difficulty_level,
                    "recommended_difficulty": new_difficulty,
                    "action": action,
                    "reason": f"Mastery level: {topic_score.mastery_level:.2f}"
                })
        
        # Generate learning path recommendations
        learning_path = []
        
        # Priority 1: Topics needing revision
        for topic in revision_topics[:2]:
            learning_path.append({
                "topic": topic,
                "priority": "High",
                "reason": "Needs revision based on forgetting curve",
                "recommended_action": "Practice with easier questions first"
            })
        
        # Priority 2: Topics with low mastery
        low_mastery_topics = [
            ts for ts in latest_score.topic_scores 
            if ts.mastery_level < 0.6 and ts.topic not in revision_topics
        ]
        
        for topic_score in low_mastery_topics[:2]:
            learning_path.append({
                "topic": topic_score.topic,
                "priority": "Medium",
                "reason": f"Low mastery level: {topic_score.mastery_level:.2f}",
                "recommended_action": "Focus on fundamental concepts"
            })
        
        # Priority 3: New topics to explore
        all_topics = ["Arrays", "Linked Lists", "Trees", "Graphs", "Sorting", "Searching", "Dynamic Programming"]
        practiced_topics = {ts.topic for ts in latest_score.topic_scores}
        new_topics = [topic for topic in all_topics if topic not in practiced_topics]
        
        for topic in new_topics[:1]:
            learning_path.append({
                "topic": topic,
                "priority": "Low",
                "reason": "New topic to explore",
                "recommended_action": "Start with beginner level questions"
            })
        
        return {
            "student_id": student_id,
            "revision_topics": revision_topics,
            "difficulty_recommendations": difficulty_recommendations,
            "learning_path": learning_path,
            "overall_recommendation": "Focus on revision topics first, then work on low mastery areas"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating recommendations: {str(e)}")

@router.get("/{student_id}/streak")
async def get_student_streak(student_id: str):
    """Get student's current streak and streak history"""
    try:
        collection = await get_collection("scores")
        
        # Get all scores for the student
        all_scores = await collection.find(
            {"student_id": student_id}
        ).sort("date", -1).to_list(None)
        
        if not all_scores:
            return {"current_streak": 0, "longest_streak": 0, "streak_history": []}
        
        # Calculate streak
        current_streak = 0
        longest_streak = 0
        streak_history = []
        
        current_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        
        for i, score_doc in enumerate(all_scores):
            score_date = score_doc["date"]
            
            if i == 0:  # Most recent score
                if score_date == current_date:
                    current_streak = 1
                elif score_date == current_date - timedelta(days=1):
                    current_streak = 1
                else:
                    current_streak = 0
            else:
                # Check if consecutive
                prev_date = all_scores[i-1]["date"]
                if (prev_date - score_date).days == 1:
                    current_streak += 1
                else:
                    # Streak broken
                    if current_streak > longest_streak:
                        longest_streak = current_streak
                    
                    streak_history.append({
                        "start_date": score_date.isoformat(),
                        "end_date": prev_date.isoformat(),
                        "length": current_streak
                    })
                    
                    current_streak = 0
        
        # Check if current streak is longest
        if current_streak > longest_streak:
            longest_streak = current_streak
        
        return {
            "current_streak": current_streak,
            "longest_streak": longest_streak,
            "streak_history": streak_history,
            "motivation_message": f"Keep going! You're on a {current_streak} day streak!"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error calculating streak: {str(e)}")

@router.get("/{student_id}/comparison")
async def get_performance_comparison(student_id: str, compare_with: str = "average"):
    """Compare student performance with benchmarks"""
    try:
        # For POC, return mock comparison data
        # In production, this would compare with actual student population data
        
        return {
            "student_id": student_id,
            "comparison_metric": compare_with,
            "performance_metrics": {
                "accuracy_rate": {"student": 85.0, "benchmark": 78.0, "percentile": 75},
                "average_score": {"student": 82.0, "benchmark": 75.0, "percentile": 80},
                "streak_days": {"student": 7, "benchmark": 5, "percentile": 85},
                "topic_coverage": {"student": 6, "benchmark": 5, "percentile": 70}
            },
            "strengths": ["Consistent practice", "Good problem-solving approach"],
            "areas_for_improvement": ["Time management", "Advanced algorithm concepts"],
            "recommendations": [
                "Focus on time optimization techniques",
                "Practice more advanced problems in weak areas",
                "Maintain current study consistency"
            ]
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating performance comparison: {str(e)}")
