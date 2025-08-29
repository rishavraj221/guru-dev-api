from datetime import datetime, date, timedelta
from typing import List, Dict, Optional, Tuple
from app.models.daily_paper import DailyPaper
from app.models.question import Question, DifficultyLevel
from app.models.score import TopicScore
from app.services.question_generator import QuestionGenerator
from app.services.score_manager import ScoreManager
from app.services.llm_service import LLMService
import re
import logging

logger = logging.getLogger(__name__)

class PaperGenerator:
    """Service for generating daily adaptive question papers using LLMs"""
    
    def __init__(self):
        self.question_generator = QuestionGenerator()
        self.score_manager = ScoreManager()
        self.llm_service = LLMService()
        
        # Paper configuration
        self.target_hours = 4.0  # Default, will be overridden by student's daily_hours
        self.max_questions = 20  # Increased to allow more questions for longer study sessions
        self.min_questions = 6
        
        # Difficulty distribution based on student level
        self.difficulty_distributions = {
            "Beginner": {"Beginner": 0.7, "Intermediate": 0.3, "Advanced": 0.0},
            "Intermediate": {"Beginner": 0.3, "Intermediate": 0.5, "Advanced": 0.2},
            "Advanced": {"Beginner": 0.1, "Intermediate": 0.4, "Advanced": 0.5}
        }
        
        # Topic coverage cycle (14 days)
        self.topic_cycle_days = 14
        self.core_topics = [
            "Arrays", "Linked Lists", "Trees", "Graphs", 
            "Sorting", "Searching", "Dynamic Programming", "Greedy"
        ]
    
    async def generate_daily_paper(
        self, 
        student_id: str, 
        current_level: str,
        topic_scores: List[TopicScore],
        last_paper_date: Optional[date] = None,
        student_daily_hours: Optional[float] = None
    ) -> DailyPaper:
        """Generate a daily paper based on student's current performance and needs"""
        
        # Use student's daily study hours if provided, otherwise use default
        if student_daily_hours:
            self.target_hours = student_daily_hours
            logger.info(f"Using student's daily study hours: {student_daily_hours}")
        else:
            logger.info(f"Using default target hours: {self.target_hours}")
        
        # Determine paper generation reason
        generation_reason = await self._determine_generation_reason(
            topic_scores, last_paper_date
        )
        
        # Get topics that need focus
        focus_topics = await self._get_focus_topics(topic_scores, current_level)
        
        # Get topics that need revision
        revision_topics = await self.score_manager.get_revision_priority_topics(topic_scores)
        
        # Calculate question distribution based on available time
        question_distribution = await self._calculate_question_distribution(
            current_level, focus_topics, revision_topics, student_daily_hours
        )
        
        # Generate questions
        logger.info(f"Generating questions for paper - Focus topics: {focus_topics}, Revision topics: {revision_topics}")
        questions = await self._generate_questions_for_paper(
            focus_topics, revision_topics, question_distribution, student_id, current_level
        )
        logger.info(f"Generated {len(questions)} questions for the paper")
        
        # Save questions to database to get their IDs
        from app.helpers.database import get_collection
        questions_collection = await get_collection("questions")
        
        question_ids = []
        for i, question in enumerate(questions):
            try:
                logger.info(f"Saving question {i+1}/{len(questions)}: {question.title}")
                
                # Convert question to dict and save to database
                # Exclude the id field to let MongoDB generate a new _id
                question_dict = question.dict(by_alias=True, exclude={"id"})
                logger.info(f"Question dict: {question_dict}")
                
                result = await questions_collection.insert_one(question_dict)
                question_id = str(result.inserted_id)
                question_ids.append(question_id)
                logger.info(f"Successfully saved question with ID: {question_id}")
                
            except Exception as e:
                logger.error(f"Failed to save question {question.title}: {e}")
                logger.error(f"Question data: {question.dict()}")
                # Continue with other questions instead of failing completely
                continue
        
        # Validate that we have questions to work with
        if not question_ids:
            logger.error("No questions were successfully saved to database")
            raise Exception("Failed to save any questions to database")
        
        logger.info(f"Successfully saved {len(question_ids)} questions to database")
        
        # Calculate paper metrics
        total_points = sum(q.points for q in questions)
        estimated_time = sum(q.expected_time_minutes for q in questions) / 60.0
        
        # Create difficulty and topic distributions
        difficulty_dist = {}
        topic_dist = {}
        
        for question in questions:
            difficulty_dist[question.difficulty.value] = difficulty_dist.get(question.difficulty.value, 0) + 1
            topic_dist[question.topic] = topic_dist.get(question.topic, 0) + 1
        
        return DailyPaper(
            date=datetime.now().replace(hour=0, minute=0, second=0, microsecond=0),
            student_id=student_id,
            questions=question_ids,
            total_points=total_points,
            estimated_time_hours=estimated_time,
            difficulty_distribution=difficulty_dist,
            topic_distribution=topic_dist,
            generation_reason=generation_reason,
            focus_topics=focus_topics,
            revision_topics=revision_topics
        )
    
    async def _determine_generation_reason(
        self, 
        topic_scores: List[TopicScore], 
        last_paper_date: Optional[date]
    ) -> str:
        """Determine why this paper is being generated using LLM if available"""
        
        if not self.llm_service.is_available():
            return self._get_fallback_generation_reason(topic_scores, last_paper_date)
        
        # Use LLM to analyze and determine generation reason
        context = self._build_generation_context(topic_scores, last_paper_date)
        
        system_message = """You are an expert DSA tutor analyzing why a daily paper needs to be generated. 
Provide a clear, specific reason for paper generation based on student performance data."""
        
        prompt = f"""
Based on this student's learning context, determine why a daily paper should be generated:

{context}

Provide a specific, clear reason for paper generation. Consider:
1. Learning continuity and progression
2. Performance gaps and weaknesses
3. Revision needs based on forgetting curve
4. Topic coverage requirements
5. Student's current learning phase

Return only the reason in 1-2 sentences.
"""
        
        try:
            response = await self.llm_service.generate_response(
                prompt, system_message=system_message, max_tokens=200
            )
            return response.strip()
        except Exception as e:
            print(f"LLM generation reason failed: {e}")
            return self._get_fallback_generation_reason(topic_scores, last_paper_date)
    
    def _build_generation_context(self, topic_scores: List[TopicScore], last_paper_date: Optional[date]) -> str:
        """Build context for LLM analysis"""
        
        context_parts = []
        
        if last_paper_date:
            days_since = (datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) - last_paper_date).days
            context_parts.append(f"Days since last paper: {days_since}")
        
        # Add performance context
        weak_topics = [ts.topic for ts in topic_scores if ts.mastery_level < 0.6]
        revision_needed = [ts.topic for ts in topic_scores if ts.retention_score < 0.6]
        
        if weak_topics:
            context_parts.append(f"Topics needing improvement: {', '.join(weak_topics)}")
        if revision_needed:
            context_parts.append(f"Topics needing revision: {', '.join(revision_needed)}")
        
        return '\n'.join(context_parts) if context_parts else "No previous performance data available"
    
    def _get_fallback_generation_reason(
        self, 
        topic_scores: List[TopicScore], 
        last_paper_date: Optional[date]
    ) -> str:
        """Fallback method for determining generation reason"""
        
        if not last_paper_date:
            return "Initial assessment"
        
        days_since_last = (datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) - last_paper_date).days
        
        if days_since_last == 1:
            return "Daily practice continuation"
        elif days_since_last > 7:
            return "Resume after break"
        elif any(ts.days_since_last_practice > 14 for ts in topic_scores):
            return "Long-term revision needed"
        else:
            return "Regular daily practice"
    
    async def _get_focus_topics(
        self, 
        topic_scores: List[TopicScore], 
        current_level: str
    ) -> List[str]:
        """Get topics that should be the focus of this paper using LLM if available"""
        
        if not self.llm_service.is_available():
            return self._get_fallback_focus_topics(topic_scores, current_level)
        
        # Use LLM to determine optimal focus topics
        performance_data = []
        for ts in topic_scores:
            retention = await self.score_manager.apply_forgetting_curve(ts)
            performance_data.append({
                "topic": ts.topic,
                "mastery": ts.mastery_level,
                "retention": retention,
                "days_since_practice": ts.days_since_last_practice,
                "practice_count": ts.practice_count
            })
        
        system_message = """You are an expert DSA tutor determining which topics should be the focus of today's practice. 
Select topics that will maximize learning effectiveness based on current performance and learning principles."""
        
        prompt = f"""
Based on this student's performance data, determine which 3-4 topics should be the focus of today's practice:

Student Level: {current_level}
Performance Data:
{self._format_performance_data_for_llm(performance_data)}

Select focus topics considering:
1. Current mastery levels (focus on areas needing improvement)
2. Retention scores (prioritize topics with low retention)
3. Practice recency (balance recent and older topics)
4. Learning progression (ensure logical topic flow)
5. Student's current level and capabilities

Return ONLY a comma-separated list of 3-4 topic names, ordered by priority.
Example: Arrays, Linked Lists, Trees
"""
        
        try:
            response = await self.llm_service.generate_response(
                prompt, system_message=system_message, max_tokens=300
            )
            
            # Parse response
            topics = [topic.strip() for topic in response.split(',')]
            # Filter to valid topics
            valid_topics = [topic for topic in topics if topic in [ts.topic for ts in topic_scores]]
            
            return valid_topics[:4]  # Limit to 4 topics
            
        except Exception as e:
            print(f"LLM focus topics failed: {e}")
            return self._get_fallback_focus_topics(topic_scores, current_level)
    
    def _format_performance_data_for_llm(self, performance_data: List[Dict]) -> str:
        """Format performance data for LLM prompt"""
        formatted = []
        for data in performance_data:
            formatted.append(
                f"- {data['topic']}: Mastery={data['mastery']:.2f}, "
                f"Retention={data['retention']:.2f}, "
                f"Days since practice={data['days_since_practice']}, "
                f"Practice count={data['practice_count']}"
            )
        return '\n'.join(formatted)
    
    def _get_fallback_focus_topics(
        self, 
        topic_scores: List[TopicScore], 
        current_level: str
    ) -> List[str]:
        """Fallback method for determining focus topics"""
        
        focus_topics = []
        
        # Add topics that haven't been practiced recently
        for topic_score in topic_scores:
            if topic_score.days_since_last_practice > 3:
                focus_topics.append(topic_score.topic)
        
        # Add topics with low mastery
        for topic_score in topic_scores:
            if topic_score.mastery_level < 0.6:
                focus_topics.append(topic_score.topic)
        
        # Ensure we have some core topics
        if not focus_topics:
            # Select topics based on current level
            if current_level == "Beginner":
                focus_topics = ["Arrays", "Linked Lists"]
            elif current_level == "Intermediate":
                focus_topics = ["Trees", "Sorting"]
            else:
                focus_topics = ["Graphs", "Dynamic Programming"]
        
        # Always ensure we have at least 4 topics for variety
        if len(focus_topics) < 4:
            # Add more topics from core topics
            for topic in self.core_topics:
                if topic not in focus_topics and len(focus_topics) < 4:
                    focus_topics.append(topic)
        
        # Limit to 4 topics per paper
        return focus_topics[:4]
    
    async def _calculate_question_distribution(
        self, 
        current_level: str, 
        focus_topics: List[str], 
        revision_topics: List[str],
        student_daily_hours: Optional[float] = None
    ) -> Dict[str, int]:
        """Calculate how many questions of each difficulty to include based on available time"""
        
        # Get base distribution for current level
        base_dist = self.difficulty_distributions.get(current_level, self.difficulty_distributions["Beginner"])
        
        # Calculate target time in minutes
        target_minutes = (student_daily_hours or self.target_hours) * 60
        
        # Estimate questions based on available time
        # Use a more realistic average time per question
        avg_time_per_question = 18  # minutes (slightly lower for better question count)
        estimated_questions = max(self.min_questions, min(self.max_questions, int(target_minutes / avg_time_per_question)))
        
        logger.info(f"Target time: {target_minutes} minutes, Estimated questions: {estimated_questions}")
        
        # Reserve some questions for revision
        revision_questions = min(len(revision_topics), 2)
        focus_questions = estimated_questions - revision_questions
        
        # Distribute focus questions by difficulty
        distribution = {}
        for difficulty, ratio in base_dist.items():
            if ratio > 0:
                count = max(1, int(focus_questions * ratio))
                distribution[difficulty] = count
        
        # Ensure we have at least one question of each difficulty
        for difficulty in ["Beginner", "Intermediate", "Advanced"]:
            if difficulty not in distribution:
                distribution[difficulty] = 1
        
        # Ensure we have enough questions by boosting the distribution
        current_total = sum(distribution.values())
        if current_total < focus_questions:
            # Add more questions to reach the target
            remaining = focus_questions - current_total
            logger.info(f"Boosting distribution by {remaining} questions to reach focus target")
            
            # Distribute remaining questions across difficulties
            difficulties = list(distribution.keys())
            for i in range(remaining):
                difficulty = difficulties[i % len(difficulties)]
                distribution[difficulty] += 1
        
        # Calculate total questions and ensure we meet the target
        total_calculated = sum(distribution.values()) + revision_questions
        
        # If we're not generating enough questions, boost the distribution
        if total_calculated < estimated_questions:
            remaining = estimated_questions - total_calculated
            logger.info(f"Boosting distribution by {remaining} questions to meet target")
            
            # Add more questions to the most common difficulty level
            most_common_difficulty = max(distribution.items(), key=lambda x: x[1])[0]
            distribution[most_common_difficulty] += remaining
        
        # Update max_questions to match our calculated distribution
        total_calculated = sum(distribution.values()) + revision_questions
        self.max_questions = total_calculated
        
        logger.info(f"Final question distribution: {distribution}, Total questions: {self.max_questions}")
        return distribution
    
    async def _generate_questions_for_paper(
        self, 
        focus_topics: List[str], 
        revision_topics: List[str], 
        difficulty_distribution: Dict[str, int],
        student_id: str,
        current_level: str
    ) -> List[Question]:
        """Generate questions for the daily paper using LLM-enhanced generation"""
        
        questions = []
        
        # Generate questions for focus topics
        target_questions = self.max_questions  # Use the calculated target
        
        for topic in focus_topics:
            for difficulty, count in difficulty_distribution.items():
                for _ in range(count):
                    if len(questions) >= target_questions:
                        break
                    
                    logger.info(f"Generating {difficulty} level question for topic: {topic}")
                    
                    # Create student context for personalized question generation
                    student_context = {
                        "current_level": current_level,
                        "student_id": student_id,
                        "topic_focus": topic,
                        "difficulty_target": difficulty
                    }
                    
                    # Determine question type based on position and difficulty for variety
                    question_index = len(questions)
                    question_type = self.question_generator.get_question_type_for_difficulty(
                        DifficultyLevel(difficulty), question_index, target_questions
                    )
                    
                    question = await self.question_generator.generate_question(
                        topic=topic,
                        difficulty=DifficultyLevel(difficulty),
                        question_type=question_type,
                        student_context=student_context
                    )
                    questions.append(question)
                    logger.info(f"Generated question: {question.title} - Type: {question.question_type.value} - Time: {question.expected_time_minutes}min - {question.content[:50]}...")
        
        # Generate revision questions
        for topic in revision_topics:
            if len(questions) >= target_questions:
                break
            
            # Revision questions are typically easier
            student_context = {
                "current_level": current_level,
                "student_id": student_id,
                "topic_focus": topic,
                "is_revision": True
            }
            
            # Use varied question types for revision questions too
            question_index = len(questions)
            question_type = self.question_generator.get_question_type_for_difficulty(
                DifficultyLevel.BEGINNER, question_index, target_questions
            )
            
            question = await self.question_generator.generate_question(
                topic=topic,
                difficulty=DifficultyLevel.BEGINNER,
                question_type=question_type,
                student_context=student_context
            )
            questions.append(question)
            logger.info(f"Generated revision question: {question.title} - Type: {question.question_type.value} - Time: {question.expected_time_minutes}min")
        
        # Ensure we have enough questions and fill up to target
        if len(questions) < target_questions:
            # Add more questions from core topics to reach target
            remaining = target_questions - len(questions)
            logger.info(f"Adding {remaining} more questions to reach target of {target_questions}")
            
            for i in range(remaining):
                topic = self.core_topics[i % len(self.core_topics)]
                # Use varied question types for fallback questions too
                question_index = len(questions)
                question_type = self.question_generator.get_question_type_for_difficulty(
                    DifficultyLevel.BEGINNER, question_index, target_questions
                )
                
                question = await self.question_generator.generate_question(
                    topic=topic,
                    difficulty=DifficultyLevel.BEGINNER,
                    question_type=question_type
                )
                questions.append(question)
                logger.info(f"Added fallback question: {question.title} - Type: {question.question_type.value}")
        
        logger.info(f"Final question count: {len(questions)}")
        return questions[:target_questions]
    
    async def validate_paper_balance(self, paper: DailyPaper) -> Dict[str, any]:
        """Validate that the paper is well-balanced using LLM if available"""
        
        if not self.llm_service.is_available():
            return self._validate_paper_balance_fallback(paper)
        
        # Use LLM to analyze paper balance
        paper_summary = {
            "total_questions": len(paper.questions),
            "estimated_time": paper.estimated_time_hours,
            "difficulty_distribution": paper.difficulty_distribution,
            "topic_distribution": paper.topic_distribution,
            "focus_topics": paper.focus_topics,
            "revision_topics": paper.revision_topics
        }
        
        system_message = """You are an expert DSA tutor validating daily practice papers. 
Analyze the paper for balance, appropriateness, and learning effectiveness."""
        
        prompt = f"""
Analyze this daily practice paper for balance and effectiveness:

Paper Summary:
{self._format_paper_summary_for_llm(paper_summary)}

Target: {self.target_hours} hours completion time

Evaluate the paper for:
1. Time balance (appropriate for target completion time)
2. Difficulty distribution (appropriate mix for student level)
3. Topic coverage (good variety and focus)
4. Learning effectiveness (will it help student progress)
5. Revision balance (appropriate mix of new and review content)

Provide validation results in this format:
Is Balanced: [true/false]
Issues: [list any problems found]
Recommendations: [specific suggestions for improvement]
Overall Assessment: [brief summary of paper quality]
"""
        
        try:
            response = await self.llm_service.generate_response(
                prompt, system_message=system_message, max_tokens=800
            )
            
            # Parse LLM response
            return self._parse_llm_validation(response)
            
        except Exception as e:
            print(f"LLM paper validation failed: {e}")
            return self._validate_paper_balance_fallback(paper)
    
    def _format_paper_summary_for_llm(self, paper_summary: Dict) -> str:
        """Format paper summary for LLM prompt"""
        return f"""
- Total Questions: {paper_summary['total_questions']}
- Estimated Time: {paper_summary['estimated_time']:.1f} hours
- Difficulty Distribution: {paper_summary['difficulty_distribution']}
- Topic Distribution: {paper_summary['topic_distribution']}
- Focus Topics: {', '.join(paper_summary['focus_topics'])}
- Revision Topics: {', '.join(paper_summary['revision_topics'])}
"""
    
    def _parse_llm_validation(self, response: str) -> Dict[str, any]:
        """Parse LLM validation response"""
        
        try:
            # Extract key information
            is_balanced = "true" in response.lower() and "is balanced" in response.lower()
            
            # Extract issues and recommendations
            issues_match = re.search(r'Issues:\s*(.*?)(?=\n|Recommendations:|$)', response, re.DOTALL | re.IGNORECASE)
            issues = [issue.strip() for issue in issues_match.group(1).split('\n') if issue.strip()] if issues_match else []
            
            recommendations_match = re.search(r'Recommendations:\s*(.*?)(?=\n|Overall Assessment:|$)', response, re.DOTALL | re.IGNORECASE)
            recommendations = [rec.strip() for rec in recommendations_match.group(1).split('\n') if rec.strip()] if recommendations_match else []
            
            assessment_match = re.search(r'Overall Assessment:\s*(.*?)(?=\n|$)', response, re.DOTALL | re.IGNORECASE)
            overall_assessment = assessment_match.group(1).strip() if assessment_match else "Assessment completed"
            
            return {
                "is_balanced": is_balanced,
                "issues": issues,
                "recommendations": recommendations,
                "overall_assessment": overall_assessment,
                "generated_by": "LLM"
            }
            
        except Exception as e:
            return {
                "is_balanced": True,
                "issues": [],
                "recommendations": [],
                "overall_assessment": f"Validation completed. Parsing error: {str(e)}",
                "generated_by": "LLM (with parsing fallback)"
            }
    
    def _validate_paper_balance_fallback(self, paper: DailyPaper) -> Dict[str, any]:
        """Fallback validation when LLM is not available"""
        
        validation_result = {
            "is_balanced": True,
            "issues": [],
            "recommendations": [],
            "overall_assessment": "Paper validated using fallback algorithm",
            "generated_by": "Fallback Algorithm"
        }
        
        # Check time distribution
        if paper.estimated_time_hours > self.target_hours * 1.2:
            validation_result["is_balanced"] = False
            validation_result["issues"].append("Paper too long")
            validation_result["recommendations"].append("Reduce number of questions or complexity")
        
        # Check difficulty distribution
        if paper.difficulty_distribution.get("Advanced", 0) > 3:
            validation_result["issues"].append("Too many advanced questions")
            validation_result["recommendations"].append("Balance with more beginner/intermediate questions")
        
        # Check topic coverage
        if len(paper.topic_distribution) < 2:
            validation_result["issues"].append("Limited topic variety")
            validation_result["recommendations"].append("Include more diverse topics")
        
        return validation_result
    
    async def get_paper_insights(self, paper: DailyPaper) -> Dict[str, any]:
        """Get insights about the generated paper using LLM if available"""
        
        if not self.llm_service.is_available():
            return self._get_fallback_paper_insights(paper)
        
        # Use LLM to generate insights
        paper_data = {
            "total_questions": len(paper.questions),
            "estimated_time": paper.estimated_time_hours,
            "difficulty_distribution": paper.difficulty_distribution,
            "topic_distribution": paper.topic_distribution,
            "focus_topics": paper.focus_topics,
            "revision_topics": paper.revision_topics,
            "generation_reason": paper.generation_reason
        }
        
        system_message = """You are an expert DSA tutor providing insights about daily practice papers. 
Analyze the paper and provide educational insights that will help students understand their learning journey."""
        
        prompt = f"""
Analyze this daily practice paper and provide educational insights:

Paper Data:
{self._format_paper_data_for_llm(paper_data)}

Provide insights about:
1. Learning objectives for this paper
2. How this paper fits into the student's learning journey
3. What skills will be developed
4. How to approach this paper effectively
5. Expected learning outcomes

Format as a clear, educational analysis that helps students understand the purpose and value of this practice session.
"""
        
        try:
            insights = await self.llm_service.generate_response(
                prompt, system_message=system_message, max_tokens=1000
            )
            
            return {
                "total_questions": len(paper.questions),
                "estimated_completion_time": f"{paper.estimated_time_hours:.1f} hours",
                "difficulty_breakdown": paper.difficulty_distribution,
                "topic_breakdown": paper.topic_distribution,
                "focus_areas": paper.focus_topics,
                "revision_topics": paper.revision_topics,
                "generation_reason": paper.generation_reason,
                "paper_complexity": "Balanced" if paper.estimated_time_hours <= 4.0 else "Challenging",
                "educational_insights": insights,
                "generated_by": "LLM"
            }
            
        except Exception as e:
            print(f"LLM paper insights failed: {e}")
            return self._get_fallback_paper_insights(paper)
    
    def _format_paper_data_for_llm(self, paper_data: Dict) -> str:
        """Format paper data for LLM prompt"""
        return f"""
- Total Questions: {paper_data['total_questions']}
- Estimated Time: {paper_data['estimated_time']:.1f} hours
- Difficulty Distribution: {paper_data['difficulty_distribution']}
- Topic Distribution: {paper_data['topic_distribution']}
- Focus Topics: {', '.join(paper_data['focus_topics'])}
- Revision Topics: {', '.join(paper_data['revision_topics'])}
- Generation Reason: {paper_data['generation_reason']}
"""
    
    def _get_fallback_paper_insights(self, paper: DailyPaper) -> Dict[str, any]:
        """Fallback insights when LLM is not available"""
        
        return {
            "total_questions": len(paper.questions),
            "estimated_completion_time": f"{paper.estimated_time_hours:.1f} hours",
            "difficulty_breakdown": paper.difficulty_distribution,
            "topic_breakdown": paper.topic_distribution,
            "focus_areas": paper.focus_topics,
            "revision_topics": paper.revision_topics,
            "generation_reason": paper.generation_reason,
            "paper_complexity": "Balanced" if paper.estimated_time_hours <= 4.0 else "Challenging",
            "educational_insights": "This paper focuses on core DSA concepts with a mix of difficulty levels to support comprehensive learning.",
            "generated_by": "Fallback Algorithm"
        }
