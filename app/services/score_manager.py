import math
from datetime import datetime, date, timedelta
from typing import List, Dict, Optional, Tuple
from app.models.score import Score, TopicScore
from app.models.answer import Answer
from app.models.question import Question
from app.services.llm_service import LLMService

class ScoreManager:
    """Service for managing student scores with LLM-powered revision strategy"""
    
    def __init__(self):
        self.llm_service = LLMService()
        
        # Ebbinghaus forgetting curve parameters
        self.forgetting_curve_params = {
            "initial_retention": 1.0,  # 100% retention immediately after learning
            "decay_rate": 0.1,         # Rate of forgetting
            "half_life_days": 1.0      # Days until 50% retention
        }
        
        # Topic difficulty progression thresholds
        self.difficulty_thresholds = {
            "Beginner": {"promote": 0.8, "demote": 0.4},
            "Intermediate": {"promote": 0.75, "demote": 0.35},
            "Advanced": {"promote": 0.7, "demote": 0.3}
        }
    
    async def calculate_daily_score(
        self, 
        answers: List[Answer], 
        questions: List[Question],
        student_id: str,
        daily_paper_id: str
    ) -> Score:
        """Calculate daily score from student answers"""
        
        total_score = 0.0
        questions_attempted = len(answers)
        questions_correct = 0
        topic_scores = {}
        
        # Group answers by topic
        for answer in answers:
            question = next((q for q in questions if q.id == answer.question_id), None)
            if not question:
                continue
            
            # Calculate score for this answer
            answer_score = answer.score or 0.0
            total_score += answer_score
            
            if answer.is_evaluated and answer.score and answer.score >= question.points * 0.6:
                questions_correct += 1
            
            # Aggregate topic scores
            if question.topic not in topic_scores:
                topic_scores[question.topic] = {
                    "total_score": 0.0,
                    "max_score": 0.0,
                    "question_count": 0,
                    "correct_count": 0
                }
            
            topic_scores[question.topic]["total_score"] += answer_score
            topic_scores[question.topic]["max_score"] += question.points
            topic_scores[question.topic]["question_count"] += 1
            
            if answer.is_evaluated and answer.score and answer.score >= question.points * 0.6:
                topic_scores[question.topic]["correct_count"] += 1
        
        # Calculate accuracy rate
        accuracy_rate = (questions_correct / questions_attempted * 100) if questions_attempted > 0 else 0.0
        
        # Create topic score objects
        topic_score_objects = []
        for topic, data in topic_scores.items():
            topic_score = TopicScore(
                topic=topic,
                current_score=data["total_score"],
                max_score=data["max_score"],
                difficulty_level=self._determine_difficulty_level(data["total_score"] / data["max_score"]),
                last_practiced=datetime.now(),
                practice_count=1,  # This will be updated with historical data
                mastery_level=data["total_score"] / data["max_score"],
                retention_score=1.0,  # Fresh practice
                days_since_last_practice=0
            )
            topic_score_objects.append(topic_score)
        
        return Score(
            student_id=student_id,
            date=datetime.now().replace(hour=0, minute=0, second=0, microsecond=0),
            daily_score=total_score,
            cumulative_score=0.0,  # Will be updated with historical data
            topic_scores=topic_score_objects,
            questions_attempted=questions_attempted,
            questions_correct=questions_correct,
            accuracy_rate=accuracy_rate,
            daily_paper_id=daily_paper_id
        )
    
    async def update_cumulative_score(self, student_id: str, new_daily_score: float) -> float:
        """Update cumulative score for a student"""
        
        # In a real implementation, this would fetch from database
        # For POC, we'll simulate cumulative score
        return new_daily_score  # Simplified for POC
    
    async def apply_forgetting_curve(self, topic_score: TopicScore) -> float:
        """Apply Ebbinghaus forgetting curve to calculate retention score"""
        
        days_since = topic_score.days_since_last_practice
        
        if days_since == 0:
            return 1.0
        
        # Ebbinghaus forgetting curve formula: R = e^(-kt)
        # where R is retention, k is decay rate, t is time in days
        
        decay_rate = self.forgetting_curve_params["decay_rate"]
        retention = math.exp(-decay_rate * days_since)
        
        # Ensure retention doesn't go below a minimum threshold
        min_retention = 0.1
        retention = max(retention, min_retention)
        
        return retention
    
    async def calculate_decayed_score(self, topic_score: TopicScore) -> float:
        """Calculate score after applying forgetting curve"""
        
        retention = await self.apply_forgetting_curve(topic_score)
        decayed_score = topic_score.current_score * retention
        
        return decayed_score
    
    async def determine_difficulty_adjustment(
        self, 
        topic_score: TopicScore, 
        recent_performance: List[float]
    ) -> Tuple[str, str]:
        """Determine if difficulty should be adjusted for a topic"""
        
        current_difficulty = topic_score.difficulty_level
        mastery_level = topic_score.mastery_level
        
        # Get thresholds for current difficulty
        thresholds = self.difficulty_thresholds.get(current_difficulty, {})
        promote_threshold = thresholds.get("promote", 0.8)
        demote_threshold = thresholds.get("demote", 0.4)
        
        # Check if student should be promoted
        if mastery_level >= promote_threshold and current_difficulty != "Advanced":
            if current_difficulty == "Beginner":
                return "Intermediate", "promote"
            elif current_difficulty == "Intermediate":
                return "Advanced", "promote"
        
        # Check if student should be demoted
        elif mastery_level <= demote_threshold and current_difficulty != "Beginner":
            if current_difficulty == "Advanced":
                return "Intermediate", "demote"
            elif current_difficulty == "Intermediate":
                return "Beginner", "demote"
        
        return current_difficulty, "maintain"
    
    async def get_revision_priority_topics(
        self, 
        topic_scores: List[TopicScore],
        days_threshold: int = 7
    ) -> List[str]:
        """Get topics that need revision based on forgetting curve and LLM analysis"""
        
        if self.llm_service.is_available():
            return await self._get_llm_revision_priorities(topic_scores, days_threshold)
        else:
            return self._get_fallback_revision_priorities(topic_scores, days_threshold)
    
    async def _get_llm_revision_priorities(
        self, 
        topic_scores: List[TopicScore], 
        days_threshold: int
    ) -> List[str]:
        """Use LLM to determine revision priorities"""
        
        # Prepare topic data for LLM analysis
        topic_data = []
        for ts in topic_scores:
            retention = await self.apply_forgetting_curve(ts)
            topic_data.append({
                "topic": ts.topic,
                "mastery_level": ts.mastery_level,
                "retention_score": retention,
                "days_since_practice": ts.days_since_last_practice,
                "practice_count": ts.practice_count,
                "current_score": ts.current_score,
                "max_score": ts.max_score
            })
        
        system_message = """You are an expert DSA tutor analyzing student performance data. 
Determine which topics need revision priority based on forgetting curve, mastery levels, and practice patterns."""

        prompt = f"""
Analyze this student's topic performance and determine revision priorities:

Topic Performance Data:
{self._format_topic_data_for_llm(topic_data)}

Days threshold for revision: {days_threshold}

Based on this data, identify which topics need revision priority. Consider:
1. Forgetting curve (retention scores below 0.6 need revision)
2. Days since last practice (more than {days_threshold} days)
3. Mastery levels (below 0.7 need reinforcement)
4. Practice patterns and score trends

Return ONLY a comma-separated list of topic names that need revision, ordered by priority (most urgent first).
Example: Arrays, Linked Lists, Trees
"""
        
        try:
            response = await self.llm_service.generate_response(
                prompt, system_message=system_message, max_tokens=500
            )
            
            # Parse the response
            topics = [topic.strip() for topic in response.split(',')]
            # Filter to only include topics that actually exist in the data
            valid_topics = [topic for topic in topics if topic in [ts.topic for ts in topic_scores]]
            
            return valid_topics
            
        except Exception as e:
            print(f"LLM revision priority failed: {e}")
            return self._get_fallback_revision_priorities(topic_scores, days_threshold)
    
    def _format_topic_data_for_llm(self, topic_data: List[Dict]) -> str:
        """Format topic data for LLM prompt"""
        formatted = []
        for data in topic_data:
            formatted.append(
                f"- {data['topic']}: Mastery={data['mastery_level']:.2f}, "
                f"Retention={data['retention_score']:.2f}, "
                f"Days since practice={data['days_since_practice']}, "
                f"Practice count={data['practice_count']}"
            )
        return '\n'.join(formatted)
    
    def _get_fallback_revision_priorities(
        self, 
        topic_scores: List[TopicScore], 
        days_threshold: int
    ) -> List[str]:
        """Fallback method for determining revision priorities"""
        
        revision_topics = []
        
        print(f"DEBUG: _get_fallback_revision_priorities called with {len(topic_scores)} topic scores, threshold: {days_threshold}")
        
        for topic_score in topic_scores:
            print(f"DEBUG: Checking topic {topic_score.topic}, days since practice: {topic_score.days_since_last_practice}, retention: {topic_score.retention_score}")
            # Check if topic hasn't been practiced recently
            if topic_score.days_since_last_practice >= days_threshold:
                revision_topics.append(topic_score.topic)
                print(f"DEBUG: Added {topic_score.topic} for recent practice")
            
            # Check if retention score is low
            if topic_score.retention_score < 0.6:  # Below 60% retention
                if topic_score.topic not in revision_topics:
                    revision_topics.append(topic_score.topic)
                    print(f"DEBUG: Added {topic_score.topic} for low retention")
        
        # Remove duplicates and return
        final_topics = list(set(revision_topics))
        print(f"DEBUG: Final revision topics: {final_topics}")
        return final_topics
    
    async def calculate_topic_coverage_score(
        self, 
        topic_scores: List[TopicScore],
        all_topics: List[str]
    ) -> Dict[str, float]:
        """Calculate how well topics are covered"""
        
        coverage_scores = {}
        
        for topic in all_topics:
            topic_score = next((ts for ts in topic_scores if ts.topic == topic), None)
            
            if topic_score:
                # Calculate coverage based on mastery and recency
                mastery_factor = topic_score.mastery_level
                recency_factor = await self.apply_forgetting_curve(topic_score)
                coverage_scores[topic] = (mastery_factor + recency_factor) / 2
            else:
                # Topic not practiced yet
                coverage_scores[topic] = 0.0
        
        return coverage_scores
    
    async def get_student_progress_summary(self, student_id: str) -> Dict[str, any]:
        """Get comprehensive progress summary for a student"""
        
        # This would fetch from database in real implementation
        # For POC, return mock data
        
        return {
            "student_id": student_id,
            "current_level": "Intermediate",
            "total_score": 1250.0,
            "streak_days": 7,
            "topics_mastered": ["Arrays", "Linked Lists"],
            "topics_in_progress": ["Trees", "Graphs"],
            "topics_needing_revision": ["Sorting"],
            "overall_mastery": 0.65,
            "recommended_focus": "Trees and Graph algorithms"
        }
    
    async def generate_learning_path_recommendations(
        self, 
        topic_scores: List[TopicScore],
        student_level: str,
        target_topics: List[str] = None
    ) -> Dict[str, any]:
        """Generate personalized learning path recommendations using LLM"""
        
        if not self.llm_service.is_available():
            return self._generate_fallback_learning_path(topic_scores, student_level)
        
        # Prepare comprehensive student data
        student_data = {
            "current_level": student_level,
            "topic_performance": [],
            "weak_areas": [],
            "strong_areas": [],
            "revision_needs": []
        }
        
        for ts in topic_scores:
            retention = await self.apply_forgetting_curve(ts)
            performance = {
                "topic": ts.topic,
                "mastery": ts.mastery_level,
                "retention": retention,
                "difficulty": ts.difficulty_level,
                "practice_count": ts.practice_count
            }
            
            student_data["topic_performance"].append(performance)
            
            if ts.mastery_level < 0.6:
                student_data["weak_areas"].append(ts.topic)
            elif ts.mastery_level > 0.8:
                student_data["strong_areas"].append(ts.topic)
            
            if retention < 0.6:
                student_data["revision_needs"].append(ts.topic)
        
        system_message = """You are an expert DSA tutor creating personalized learning paths. 
Design a comprehensive study plan that addresses the student's specific needs and learning goals."""

        prompt = f"""
Create a personalized learning path for this DSA student:

Student Profile:
- Current Level: {student_level}
- Weak Areas: {', '.join(student_data['weak_areas'])}
- Strong Areas: {', '.join(student_data['strong_areas'])}
- Topics Needing Revision: {', '.join(student_data['revision_needs'])}

Target Topics: {', '.join(target_topics) if target_topics else 'All DSA topics'}

Create a comprehensive learning path that includes:
1. Immediate Focus Areas (next 1-2 weeks)
2. Short-term Goals (next month)
3. Medium-term Objectives (next 3 months)
4. Specific Learning Activities
5. Recommended Practice Schedule
6. Success Metrics

Provide actionable, specific recommendations that will help this student progress effectively.
"""
        
        try:
            response = await self.llm_service.generate_response(
                prompt, system_message=system_message, max_tokens=2000
            )
            
            return {
                "student_id": "student_id",  # This would be passed in
                "learning_path": response,
                "generated_by": "LLM",
                "focus_areas": student_data["weak_areas"],
                "revision_topics": student_data["revision_needs"],
                "confidence_level": "High"
            }
            
        except Exception as e:
            print(f"LLM learning path generation failed: {e}")
            return self._generate_fallback_learning_path(topic_scores, student_level)
    
    def _generate_fallback_learning_path(
        self, 
        topic_scores: List[TopicScore], 
        student_level: str
    ) -> Dict[str, any]:
        """Generate basic learning path when LLM is not available"""
        
        weak_topics = [ts.topic for ts in topic_scores if ts.mastery_level < 0.6]
        strong_topics = [ts.topic for ts in topic_scores if ts.mastery_level > 0.8]
        
        return {
            "student_id": "student_id",
            "learning_path": f"Focus on {', '.join(weak_topics)} while maintaining {', '.join(strong_topics)}",
            "generated_by": "Fallback Algorithm",
            "focus_areas": weak_topics,
            "revision_topics": [ts.topic for ts in topic_scores if ts.retention_score < 0.6],
            "confidence_level": "Medium"
        }
    
    async def get_adaptive_practice_recommendations(
        self, 
        topic_scores: List[TopicScore],
        student_level: str,
        available_time_hours: float = 4.0
    ) -> Dict[str, any]:
        """Get adaptive practice recommendations based on current performance"""
        
        if not self.llm_service.is_available():
            return self._get_fallback_practice_recommendations(topic_scores, available_time_hours)
        
        # Analyze current performance patterns
        performance_summary = {
            "weak_topics": [ts.topic for ts in topic_scores if ts.mastery_level < 0.6],
            "medium_topics": [ts.topic for ts in topic_scores if 0.6 <= ts.mastery_level < 0.8],
            "strong_topics": [ts.topic for ts in topic_scores if ts.mastery_level >= 0.8],
            "revision_needed": [ts.topic for ts in topic_scores if ts.retention_score < 0.6]
        }
        
        system_message = """You are an expert DSA tutor creating personalized practice recommendations. 
Design practice sessions that optimize learning based on the student's current performance and available time."""

        prompt = f"""
Create a personalized practice plan for this DSA student:

Student Level: {student_level}
Available Time: {available_time_hours} hours

Current Performance:
- Weak Topics: {', '.join(performance_summary['weak_topics'])}
- Medium Topics: {', '.join(performance_summary['medium_topics'])}
- Strong Topics: {', '.join(performance_summary['strong_topics'])}
- Need Revision: {', '.join(performance_summary['revision_needed'])}

Create a practice plan that:
1. Allocates time proportionally to weak areas
2. Includes revision for topics with low retention
3. Maintains strong topics with challenging problems
4. Provides variety in question types and difficulty
5. Optimizes for the available {available_time_hours} hours

Include specific recommendations for:
- Time allocation per topic
- Question types to focus on
- Difficulty progression strategy
- Revision schedule
- Success metrics
"""
        
        try:
            response = await self.llm_service.generate_response(
                prompt, system_message=system_message, max_tokens=1500
            )
            
            return {
                "practice_plan": response,
                "time_allocation": f"{available_time_hours} hours",
                "focus_areas": performance_summary["weak_topics"],
                "revision_topics": performance_summary["revision_needed"],
                "generated_by": "LLM"
            }
            
        except Exception as e:
            print(f"LLM practice recommendations failed: {e}")
            return self._get_fallback_practice_recommendations(topic_scores, available_time_hours)
    
    def _get_fallback_practice_recommendations(
        self, 
        topic_scores: List[TopicScore], 
        available_time_hours: float
    ) -> Dict[str, any]:
        """Generate basic practice recommendations when LLM is not available"""
        
        weak_topics = [ts.topic for ts in topic_scores if ts.mastery_level < 0.6]
        revision_topics = [ts.topic for ts in topic_scores if ts.retention_score < 0.6]
        
        # Simple time allocation
        weak_time = available_time_hours * 0.6
        revision_time = available_time_hours * 0.3
        maintenance_time = available_time_hours * 0.1
        
        return {
            "practice_plan": f"Focus {weak_time:.1f}h on weak topics, {revision_time:.1f}h on revision, {maintenance_time:.1f}h on maintenance",
            "time_allocation": f"{available_time_hours} hours",
            "focus_areas": weak_topics,
            "revision_topics": revision_topics,
            "generated_by": "Fallback Algorithm"
        }
    
    def _determine_difficulty_level(self, score_ratio: float) -> str:
        """Determine difficulty level based on score ratio"""
        
        if score_ratio >= 0.8:
            return "Advanced"
        elif score_ratio >= 0.6:
            return "Intermediate"
        else:
            return "Beginner"
