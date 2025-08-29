import re
import json
from typing import Dict, Any, List, Tuple
from app.models.question import Question, QuestionType
from app.models.answer import Answer
from app.services.llm_service import LLMService

class AnswerEvaluator:
    """Service for evaluating student answers using LLMs"""
    
    def __init__(self):
        self.llm_service = LLMService()
        
        # Scoring rubrics for different question types
        self.scoring_rubrics = {
            QuestionType.CODE: {
                "correctness": 0.4,
                "efficiency": 0.3,
                "readability": 0.2,
                "documentation": 0.1
            },
            QuestionType.ESSAY: {
                "content_accuracy": 0.4,
                "completeness": 0.3,
                "clarity": 0.2,
                "examples": 0.1
            },
            QuestionType.MULTIPLE_CHOICE: {
                "correctness": 1.0
            },
            QuestionType.SINGLE_CHOICE: {
                "correctness": 1.0
            },
            QuestionType.ONE_WORD: {
                "correctness": 0.7,
                "precision": 0.3
            }
        }
    
    async def evaluate_answer(self, answer: Answer, question: Question) -> Dict[str, Any]:
        """Evaluate a student's answer using LLM and provide detailed feedback"""
        
        evaluation_result = {
            "score": 0.0,
            "max_score": question.points,
            "feedback": "",
            "evaluation_details": {},
            "is_correct": False
        }
        
        try:
            if self.llm_service.is_available():
                result = await self._evaluate_with_llm(answer, question)
            else:
                result = await self._evaluate_with_fallback(answer, question)
            
            evaluation_result.update(result)
            
        except Exception as e:
            evaluation_result["feedback"] = f"Evaluation error: {str(e)}"
            evaluation_result["score"] = 0.0
        
        return evaluation_result
    
    async def _evaluate_with_llm(self, answer: Answer, question: Question) -> Dict[str, Any]:
        """Evaluate answer using LLM for comprehensive assessment"""
        
        system_message = """You are an expert DSA tutor evaluating student answers. 
Provide fair, constructive, and educational feedback. Focus on helping students learn and improve."""

        prompt = f"""
Evaluate this student's answer for the following question:

Question: {question.title}
Content: {question.content}
Question Type: {question.question_type.value}
Difficulty: {question.difficulty.value}
Topic: {question.topic}
Expected Keywords: {', '.join(question.expected_keywords) if question.expected_keywords else 'None'}
Max Points: {question.points}

Student's Answer:
{answer.content}

Please evaluate this answer and provide:

1. Score: [Give a score out of {question.points}]
2. Is Correct: [true/false based on whether the answer demonstrates understanding]
3. Feedback: [Detailed, constructive feedback explaining strengths and areas for improvement]
4. Evaluation Details: [Breakdown of scoring in JSON format]

For the evaluation details, use this structure:
{{
    "correctness": [score out of 1.0],
    "completeness": [score out of 1.0],
    "accuracy": [score out of 1.0],
    "understanding": [score out of 1.0],
    "strengths": ["list of what the student did well"],
    "areas_for_improvement": ["list of specific areas to work on"],
    "suggestions": ["concrete suggestions for improvement"]
}}

Be encouraging but honest. Focus on learning outcomes and provide actionable feedback.
"""
        
        # Generate evaluation using LLM
        response = await self.llm_service.generate_response(
            prompt, system_message=system_message, max_tokens=1500
        )
        
        # Parse LLM response
        parsed_result = self._parse_llm_evaluation(response, question.points)
        
        return parsed_result
    
    def _parse_llm_evaluation(self, response: str, max_points: int) -> Dict[str, Any]:
        """Parse LLM evaluation response"""
        
        try:
            # Extract score
            score_match = re.search(r'Score:\s*(\d+(?:\.\d+)?)', response, re.IGNORECASE)
            score = float(score_match.group(1)) if score_match else 0.0
            
            # Extract correctness
            correct_match = re.search(r'Is Correct:\s*(true|false)', response, re.IGNORECASE)
            is_correct = correct_match.group(1).lower() == 'true' if correct_match else False
            
            # Extract feedback
            feedback_match = re.search(r'Feedback:\s*(.*?)(?=\n\d\.|$)', response, re.DOTALL | re.IGNORECASE)
            feedback = feedback_match.group(1).strip() if feedback_match else "Evaluation completed."
            
            # Extract evaluation details
            details_match = re.search(r'Evaluation Details:\s*(\{.*\})', response, re.DOTALL | re.IGNORECASE)
            evaluation_details = {}
            
            if details_match:
                try:
                    details_json = details_match.group(1)
                    evaluation_details = json.loads(details_json)
                except json.JSONDecodeError:
                    evaluation_details = {"parsing_error": "Could not parse evaluation details"}
            
            return {
                "score": min(score, max_points),  # Ensure score doesn't exceed max points
                "feedback": feedback,
                "evaluation_details": evaluation_details,
                "is_correct": is_correct
            }
            
        except Exception as e:
            # Fallback parsing
            return {
                "score": 0.0,
                "feedback": f"Evaluation completed. Raw response: {response[:200]}...",
                "evaluation_details": {"parsing_error": str(e)},
                "is_correct": False
            }
    
    async def _evaluate_with_fallback(self, answer: Answer, question: Question) -> Dict[str, Any]:
        """Fallback evaluation when LLM is not available"""
        
        if question.question_type == QuestionType.CODE:
            result = await self._evaluate_code_answer(answer.content, question)
        elif question.question_type == QuestionType.ESSAY:
            result = await self._evaluate_essay_answer(answer.content, question)
        elif question.question_type in [QuestionType.MULTIPLE_CHOICE, QuestionType.SINGLE_CHOICE]:
            result = await self._evaluate_mcq_answer(answer.content, question)
        elif question.question_type == QuestionType.ONE_WORD:
            result = await self._evaluate_one_word_answer(answer.content, question)
        else:
            result = await self._evaluate_generic_answer(answer.content, question)
        
        return result
    
    async def _evaluate_code_answer(self, content: str, question: Question) -> Dict[str, Any]:
        """Evaluate coding answers using fallback method"""
        
        score = 0.0
        feedback_parts = []
        details = {}
        
        # Check for expected keywords
        keyword_score = 0.0
        if question.expected_keywords:
            found_keywords = []
            for keyword in question.expected_keywords:
                if keyword.lower() in content.lower():
                    found_keywords.append(keyword)
                    keyword_score += 1.0
            
            keyword_score = (keyword_score / len(question.expected_keywords)) * 0.3
            details["keyword_matching"] = {
                "found": found_keywords,
                "expected": question.expected_keywords,
                "score": keyword_score
            }
        
        # Check code structure
        structure_score = 0.0
        if "def " in content or "function " in content:
            structure_score = 0.2
            feedback_parts.append("✓ Function definition present")
        else:
            feedback_parts.append("✗ Missing function definition")
        
        # Check for basic programming elements
        programming_score = 0.0
        if any(element in content for element in ["if ", "for ", "while ", "return"]):
            programming_score = 0.2
            feedback_parts.append("✓ Basic programming constructs used")
        else:
            feedback_parts.append("✗ Missing basic programming constructs")
        
        # Check for comments/documentation
        doc_score = 0.0
        if "#" in content or "//" in content or '"""' in content:
            doc_score = 0.1
            feedback_parts.append("✓ Code documentation present")
        else:
            feedback_parts.append("✗ Code lacks documentation")
        
        # Calculate total score
        total_score = keyword_score + structure_score + programming_score + doc_score
        score = total_score * question.points
        
        # Generate feedback
        if score >= question.points * 0.8:
            feedback = "Excellent work! Your solution demonstrates good understanding."
        elif score >= question.points * 0.6:
            feedback = "Good effort! Some areas for improvement identified."
        elif score >= question.points * 0.4:
            feedback = "Fair attempt. Focus on the identified areas for better results."
        else:
            feedback = "Needs improvement. Review the concepts and try again."
        
        feedback_parts.insert(0, feedback)
        
        return {
            "score": score,
            "feedback": " ".join(feedback_parts),
            "evaluation_details": details,
            "is_correct": score >= question.points * 0.6
        }
    
    async def _evaluate_essay_answer(self, content: str, question: Question) -> Dict[str, Any]:
        """Evaluate essay answers using fallback method"""
        
        score = 0.0
        feedback_parts = []
        details = {}
        
        # Check content length
        word_count = len(content.split())
        length_score = min(word_count / 100, 1.0) * 0.2  # Expect at least 100 words
        
        # Check for expected keywords
        keyword_score = 0.0
        if question.expected_keywords:
            found_keywords = []
            for keyword in question.expected_keywords:
                if keyword.lower() in content.lower():
                    found_keywords.append(keyword)
                    keyword_score += 1.0
            
            keyword_score = (keyword_score / len(question.expected_keywords)) * 0.4
            details["keyword_matching"] = {
                "found": found_keywords,
                "expected": question.expected_keywords,
                "score": keyword_score
            }
        
        # Check for examples
        example_score = 0.0
        if any(word in content.lower() for word in ["example", "instance", "case", "scenario"]):
            example_score = 0.2
            feedback_parts.append("✓ Examples provided")
        else:
            feedback_parts.append("✗ Consider adding examples")
        
        # Check for structure
        structure_score = 0.0
        if any(word in content.lower() for word in ["first", "second", "finally", "conclusion"]):
            structure_score = 0.2
            feedback_parts.append("✓ Well-structured response")
        else:
            feedback_parts.append("✗ Consider better structure")
        
        total_score = keyword_score + example_score + structure_score + length_score
        score = total_score * question.points
        
        # Generate feedback
        if score >= question.points * 0.8:
            feedback = "Excellent explanation! Comprehensive and well-structured."
        elif score >= question.points * 0.6:
            feedback = "Good explanation with room for improvement."
        elif score >= question.points * 0.4:
            feedback = "Fair explanation. Focus on completeness and examples."
        else:
            feedback = "Needs improvement. Expand on concepts and add examples."
        
        feedback_parts.insert(0, feedback)
        
        return {
            "score": score,
            "feedback": " ".join(feedback_parts),
            "evaluation_details": details,
            "is_correct": score >= question.points * 0.6
        }
    
    async def _evaluate_mcq_answer(self, content: str, question: Question) -> Dict[str, Any]:
        """Evaluate multiple choice answers"""
        
        # For MCQ, check if answer matches correct answer
        is_correct = content.strip().lower() == question.correct_answer.lower()
        score = question.points if is_correct else 0.0
        
        feedback = "Correct answer!" if is_correct else f"Incorrect. The correct answer is: {question.correct_answer}"
        
        return {
            "score": score,
            "feedback": feedback,
            "evaluation_details": {"correct_answer": question.correct_answer},
            "is_correct": is_correct
        }
    
    async def _evaluate_one_word_answer(self, content: str, question: Question) -> Dict[str, Any]:
        """Evaluate one-word answers"""
        
        # Check for exact match or close match
        student_answer = content.strip().lower()
        expected_keywords = [kw.lower() for kw in question.expected_keywords]
        
        exact_match = student_answer in expected_keywords
        partial_match = any(keyword in student_answer or student_answer in keyword for keyword in expected_keywords)
        
        if exact_match:
            score = question.points
            feedback = "Perfect answer!"
        elif partial_match:
            score = question.points * 0.7
            feedback = "Close answer! Consider being more specific."
        else:
            score = 0.0
            feedback = f"Incorrect. Expected keywords: {', '.join(question.expected_keywords)}"
        
        return {
            "score": score,
            "feedback": feedback,
            "evaluation_details": {"expected_keywords": question.expected_keywords},
            "is_correct": exact_match
        }
    
    async def _evaluate_generic_answer(self, content: str, question: Question) -> Dict[str, Any]:
        """Generic evaluation for other question types"""
        
        # Basic evaluation based on content length and keyword matching
        word_count = len(content.split())
        keyword_score = 0.0
        
        if question.expected_keywords:
            found_keywords = [kw for kw in question.expected_keywords if kw.lower() in content.lower()]
            keyword_score = len(found_keywords) / len(question.expected_keywords)
        
        score = (keyword_score * 0.7 + min(word_count / 50, 1.0) * 0.3) * question.points
        
        feedback = f"Answer evaluated based on keyword matching and content completeness. Score: {score:.1f}/{question.points}"
        
        return {
            "score": score,
            "feedback": feedback,
            "evaluation_details": {"word_count": word_count, "keyword_score": keyword_score},
            "is_correct": score >= question.points * 0.6
        }
    
    async def generate_learning_recommendations(self, answer: Answer, question: Question, evaluation: Dict[str, Any]) -> List[str]:
        """Generate personalized learning recommendations based on answer evaluation"""
        
        if not self.llm_service.is_available():
            return self._generate_fallback_recommendations(evaluation)
        
        system_message = """You are an expert DSA tutor providing personalized learning recommendations. 
Focus on actionable, specific advice that will help the student improve."""
        
        prompt = f"""
Based on this student's answer evaluation, provide 3-5 specific learning recommendations:

Question: {question.title}
Topic: {question.topic}
Difficulty: {question.difficulty.value}
Student's Answer: {answer.content[:500]}...
Score: {evaluation['score']}/{evaluation['max_score']}
Feedback: {evaluation['feedback']}

Provide specific, actionable recommendations that will help this student improve in {question.topic}.
Focus on:
1. What concepts to review
2. What practice exercises to do
3. What resources to use
4. How to approach similar problems

Format as a numbered list of specific recommendations.
"""
        
        try:
            response = await self.llm_service.generate_response(
                prompt, system_message=system_message, max_tokens=800
            )
            
            # Parse recommendations
            recommendations = []
            lines = response.split('\n')
            for line in lines:
                line = line.strip()
                if line and (line[0].isdigit() or line.startswith('•') or line.startswith('-')):
                    # Clean up the recommendation
                    clean_rec = re.sub(r'^\d+\.\s*|^[•\-]\s*', '', line)
                    if clean_rec:
                        recommendations.append(clean_rec)
            
            return recommendations[:5]  # Limit to 5 recommendations
            
        except Exception as e:
            return self._generate_fallback_recommendations(evaluation)
    
    def _generate_fallback_recommendations(self, evaluation: Dict[str, Any]) -> List[str]:
        """Generate basic recommendations when LLM is not available"""
        
        score_ratio = evaluation.get('score', 0) / evaluation.get('max_score', 1)
        
        if score_ratio >= 0.8:
            return [
                "Great work! Continue practicing to maintain your high level of understanding.",
                "Try more challenging problems in this topic to push your skills further.",
                "Consider helping other students to reinforce your knowledge."
            ]
        elif score_ratio >= 0.6:
            return [
                "Review the core concepts of this topic to strengthen your foundation.",
                "Practice similar problems to build confidence and speed.",
                "Focus on the specific areas mentioned in the feedback."
            ]
        else:
            return [
                "Start with basic concepts and build up gradually.",
                "Use additional learning resources like tutorials and examples.",
                "Practice with simpler problems before attempting more complex ones.",
                "Consider seeking help from a tutor or study group."
            ]
