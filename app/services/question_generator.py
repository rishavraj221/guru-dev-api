import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from app.models.question import Question, QuestionType, DifficultyLevel
from app.models.topic import Topic
from app.services.llm_service import LLMService

import logging
logger = logging.getLogger(__name__)

class QuestionGenerator:
    """Service for generating adaptive questions using LLMs"""
    
    def __init__(self):
        self.llm_service = LLMService()
        
        # Question type distribution for variety
        self.question_type_distribution = {
            "Beginner": {
                QuestionType.CODE: 0.3,
                QuestionType.MULTIPLE_CHOICE: 0.3,
                QuestionType.SINGLE_CHOICE: 0.2,
                QuestionType.ESSAY: 0.1,
                QuestionType.ONE_WORD: 0.1
            },
            "Intermediate": {
                QuestionType.CODE: 0.4,
                QuestionType.MULTIPLE_CHOICE: 0.25,
                QuestionType.SINGLE_CHOICE: 0.2,
                QuestionType.ESSAY: 0.1,
                QuestionType.ONE_WORD: 0.05
            },
            "Advanced": {
                QuestionType.CODE: 0.5,
                QuestionType.MULTIPLE_CHOICE: 0.2,
                QuestionType.SINGLE_CHOICE: 0.15,
                QuestionType.ESSAY: 0.1,
                QuestionType.ONE_WORD: 0.05
            }
        }
        
        # Time estimates for different question types and difficulties
        self.time_estimates = {
            QuestionType.CODE: {
                DifficultyLevel.BEGINNER: 20,
                DifficultyLevel.INTERMEDIATE: 35,
                DifficultyLevel.ADVANCED: 55
            },
            QuestionType.MULTIPLE_CHOICE: {
                DifficultyLevel.BEGINNER: 8,
                DifficultyLevel.INTERMEDIATE: 12,
                DifficultyLevel.ADVANCED: 18
            },
            QuestionType.SINGLE_CHOICE: {
                DifficultyLevel.BEGINNER: 6,
                DifficultyLevel.INTERMEDIATE: 10,
                DifficultyLevel.ADVANCED: 15
            },
            QuestionType.ESSAY: {
                DifficultyLevel.BEGINNER: 15,
                DifficultyLevel.INTERMEDIATE: 25,
                DifficultyLevel.ADVANCED: 40
            },
            QuestionType.ONE_WORD: {
                DifficultyLevel.BEGINNER: 3,
                DifficultyLevel.INTERMEDIATE: 5,
                DifficultyLevel.ADVANCED: 8
            },
            QuestionType.TRUE_FALSE: {
                DifficultyLevel.BEGINNER: 2,
                DifficultyLevel.INTERMEDIATE: 4,
                DifficultyLevel.ADVANCED: 6
            }
        }
        
        # Fallback templates for when LLM is not available
        self.fallback_templates = {
            "Arrays": {
                "Beginner": [
                    "Reverse an array in-place",
                    "Find the maximum element in an array",
                    "Calculate the sum of array elements",
                    "Check if array is sorted",
                    "Find duplicate elements in an array"
                ],
                "Intermediate": [
                    "Implement two-pointer technique",
                    "Find subarray with given sum",
                    "Sort array using merge sort",
                    "Find kth largest element",
                    "Implement sliding window technique"
                ],
                "Advanced": [
                    "Find longest increasing subsequence",
                    "Implement segment tree operations",
                    "Solve maximum subarray sum problem",
                    "Find all possible subarrays",
                    "Implement sparse table for range queries"
                ]
            },
            "Linked Lists": {
                "Beginner": [
                    "Reverse a linked list",
                    "Find middle element",
                    "Detect cycle in linked list",
                    "Remove nth node from end",
                    "Check if list is palindrome"
                ],
                "Intermediate": [
                    "Merge two sorted linked lists",
                    "Add two numbers represented by linked lists",
                    "Remove duplicates from sorted list",
                    "Find intersection of two lists",
                    "Sort linked list using merge sort"
                ],
                "Advanced": [
                    "Flatten a multilevel linked list",
                    "Clone linked list with random pointer",
                    "Reorder linked list",
                    "Find starting node of cycle",
                    "Implement LRU cache using linked list"
                ]
            }
        }
    
    def get_question_type_for_difficulty(self, difficulty: DifficultyLevel, question_index: int, total_questions: int) -> QuestionType:
        """Get appropriate question type based on difficulty and position"""
        distribution = self.question_type_distribution.get(difficulty.value, self.question_type_distribution["Beginner"])
        
        # Create a balanced distribution
        if question_index < total_questions * distribution[QuestionType.CODE]:
            return QuestionType.CODE
        elif question_index < total_questions * (distribution[QuestionType.CODE] + distribution[QuestionType.MULTIPLE_CHOICE]):
            return QuestionType.MULTIPLE_CHOICE
        elif question_index < total_questions * (distribution[QuestionType.CODE] + distribution[QuestionType.MULTIPLE_CHOICE] + distribution[QuestionType.SINGLE_CHOICE]):
            return QuestionType.SINGLE_CHOICE
        elif question_index < total_questions * (distribution[QuestionType.CODE] + distribution[QuestionType.MULTIPLE_CHOICE] + distribution[QuestionType.SINGLE_CHOICE] + distribution[QuestionType.ESSAY]):
            return QuestionType.ESSAY
        else:
            return QuestionType.ONE_WORD
    
    def get_time_estimate(self, question_type: QuestionType, difficulty: DifficultyLevel) -> int:
        """Get time estimate for a specific question type and difficulty"""
        return self.time_estimates.get(question_type, {}).get(difficulty, 20)
    
    async def generate_question(
        self, 
        topic: str, 
        difficulty: DifficultyLevel,
        question_type: QuestionType = QuestionType.CODE,
        student_context: Optional[Dict] = None
    ) -> Question:
        """Generate a question using LLM for a specific topic and difficulty"""
        
        # Check if LLM is available
        if self.llm_service.is_available():
            try:
                return await self._generate_question_with_llm(
                    topic, difficulty, question_type, student_context
                )
            except Exception as e:
                print(f"LLM generation failed, falling back to templates: {e}")
                return await self._generate_question_with_template(
                    topic, difficulty, question_type
                )
        else:
            return await self._generate_question_with_template(
                topic, difficulty, question_type
            )
    
    async def _generate_question_with_llm(
        self,
        topic: str,
        difficulty: DifficultyLevel,
        question_type: QuestionType,
        student_context: Optional[Dict] = None
    ) -> Question:
        """Generate question using LLM"""
        
        # Build context-aware prompt
        context_info = ""
        if student_context:
            context_info = f"""
Student Context:
- Current Level: {student_context.get('current_level', 'Unknown')}
- Recent Performance: {student_context.get('recent_performance', 'Unknown')}
- Preferred Learning Style: {student_context.get('learning_style', 'Unknown')}
"""
        
        # Customize prompt based on question type
        type_specific_instructions = self._get_type_specific_instructions(question_type)
        
        system_message = f"""You are an expert DSA tutor creating {question_type.value} questions for students. 
Create COMPLETE, DETAILED problem statements that include:
- Clear problem description with specific requirements
- Appropriate format for {question_type.value} questions
- Multiple concrete examples with explanations
- Expected time and space complexity constraints (for coding questions)
- Edge cases and constraints to consider

Your questions should be self-contained and provide all necessary information for students to solve them."""

        prompt = f"""
Create a {difficulty.value} level {question_type.value} question about {topic} in the style of DSA practice problems.

Requirements:
- Create a COMPLETE, DETAILED problem statement
- Include specific problem description with clear requirements
- Provide concrete examples with input/output where appropriate
- For coding questions: specify expected time and space complexity constraints
- Include edge cases and constraints
- Make it engaging and educational for {difficulty.value} level students

{type_specific_instructions}

{context_info}

Please provide the question in this EXACT format:
Title: [Specific, descriptive question title]
Content: [COMPLETE problem statement including:
- Problem description with clear requirements
- Input/Output format specifications (if applicable)
- 2-3 concrete examples with explanations
- Expected time complexity: O(...) (for coding questions)
- Expected space complexity: O(...) (for coding questions)
- Any additional constraints or edge cases to consider]
Expected Keywords: [List of key concepts students should demonstrate]
Time Estimate: [Estimated minutes to solve]
Points: [Point value for this question]
Tags: [Relevant tags for categorization]

IMPORTANT: The Content field must be a COMPLETE, DETAILED problem statement that a student can solve without needing additional information.
"""
        
        # Generate question using LLM
        response = await self.llm_service.generate_response(
            prompt, system_message=system_message
        )
        
        # Log LLM response for debugging
        logger.info(f"LLM Response for {topic} {difficulty.value} question:")
        logger.info(f"Prompt: {prompt}")
        logger.info(f"Response: {response}")
        
        # Parse LLM response and create question
        try:
            question_data = self._parse_llm_response(response, topic, difficulty, question_type)
            # Log the parsed question data
            logger.info(f"Parsed question data: {question_data}")
        except Exception as e:
            logger.error(f"Failed to parse LLM response: {e}")
            logger.error(f"LLM Response: {response}")
            # Fall back to template generation
            return await self._generate_question_with_template(
                topic, difficulty, question_type
            )
        
        try:
            question = Question(**question_data)
            logger.info(f"Successfully created Question model: {question.title}")
            return question
        except Exception as e:
            logger.error(f"Failed to create Question model: {e}")
            logger.error(f"Question data: {question_data}")
            # Fall back to template generation
            return await self._generate_question_with_template(
                topic, difficulty, question_type
            )
    
    def _get_type_specific_instructions(self, question_type: QuestionType) -> str:
        """Get type-specific instructions for LLM prompt"""
        instructions = {
            QuestionType.CODE: """
For coding questions:
- Provide clear input/output specifications
- Include multiple test cases with explanations
- Specify time and space complexity requirements
- Include edge cases and constraints
- Make it similar to LeetCode problems""",
            
            QuestionType.MULTIPLE_CHOICE: """
For multiple choice questions:
- Provide 4-5 answer options (A, B, C, D, E)
- Include one correct answer and plausible distractors
- Focus on conceptual understanding
- Include brief explanations for each option""",
            
            QuestionType.SINGLE_CHOICE: """
For single choice questions:
- Provide 4 answer options (A, B, C, D)
- Include one correct answer and plausible distractors
- Focus on specific concept testing
- Include brief explanations for each option""",
            
            QuestionType.ESSAY: """
For essay questions:
- Ask for detailed explanations of concepts
- Request step-by-step problem-solving approaches
- Include specific points to cover
- Ask for examples and applications""",
            
            QuestionType.ONE_WORD: """
For one-word answer questions:
- Ask for specific terms, concepts, or values
- Make questions precise and focused
- Include context that leads to a single correct answer""",
            
            QuestionType.TRUE_FALSE: """
For true/false questions:
- Make statements clear and unambiguous
- Focus on important concepts
- Include brief explanations for the correct answer"""
        }
        return instructions.get(question_type, "")
    
    def _parse_llm_response(
        self, 
        response: str, 
        topic: str, 
        difficulty: DifficultyLevel, 
        question_type: QuestionType
    ) -> Dict:
        """Parse LLM response and extract question components"""
        
        # Extract information from LLM response
        title = self._extract_field(response, "Title:")
        print(f"DEBUG: Title: {title}")
        content = self._extract_field(response, "Content:")
        expected_keywords = self._extract_field(response, "Expected Keywords:")
        time_estimate = self._extract_field(response, "Time Estimate:")
        points = self._extract_field(response, "Points:")
        tags = self._extract_field(response, "Tags:")
        
        # Clean and process extracted data
        title = title or f"{difficulty.value} level {topic} question"
        content = content or f"Solve a {difficulty.value.lower()} level problem in {topic}"
        
        # Process expected keywords
        if expected_keywords:
            keywords = [kw.strip() for kw in expected_keywords.split(',')]
        else:
            keywords = self._get_default_keywords(topic, difficulty)
        
        # Process time estimate - use our calculated estimate if LLM doesn't provide one
        try:
            time_minutes = int(time_estimate) if time_estimate else self.get_time_estimate(question_type, difficulty)
        except:
            time_minutes = self.get_time_estimate(question_type, difficulty)
        
        # Process points
        try:
            point_value = int(points) if points else self._get_default_points(difficulty)
        except:
            point_value = self._get_default_points(difficulty)
        
        # Process tags
        if tags:
            tag_list = [tag.strip() for tag in tags.split(',')]
        else:
            tag_list = [topic, difficulty.value, question_type.value]
        
        return {
            "title": title,
            "content": content,
            "question_type": question_type,
            "difficulty": difficulty,
            "topic": topic,
            "category": self._get_category_for_topic(topic),
            "expected_time_minutes": time_minutes,
            "points": point_value,
            "expected_keywords": keywords,
            "tags": tag_list
        }
    
    def _extract_field(self, response: str, field_name: str) -> Optional[str]:
        """Extract field value from LLM response"""
        try:
            start_idx = response.find(field_name)
            if start_idx == -1:
                return None
            
            start_idx += len(field_name)
            
            # Look for the next field or end of response
            next_fields = ["Title:", "Content:", "Expected Keywords:", "Time Estimate:", "Points:", "Tags:"]
            end_idx = len(response)
            
            for next_field in next_fields:
                if next_field != field_name:
                    next_pos = response.find(next_field, start_idx)
                    if next_pos != -1 and next_pos < end_idx:
                        end_idx = next_pos
            
            # If no next field found, look for double newline or end of response
            if end_idx == len(response):
                # Try to find double newline (end of current field)
                double_newline = response.find('\n\n', start_idx)
                if double_newline != -1:
                    end_idx = double_newline
            
            extracted = response[start_idx:end_idx].strip()
            logger.info(f"Extracted {field_name}: {extracted[:100]}...")
            return extracted
            
        except Exception as e:
            logger.error(f"Error extracting field {field_name}: {e}")
            return None
    
    async def _generate_question_with_template(
        self, 
        topic: str, 
        difficulty: DifficultyLevel,
        question_type: QuestionType
    ) -> Question:
        """Generate question using fallback templates"""
        
        # Get template for the topic and difficulty
        templates = self.fallback_templates.get(topic, {}).get(difficulty.value, [])
        
        if not templates:
            # Fallback template
            templates = [f"Solve a {difficulty.value.lower()} level problem in {topic}"]
        
        # Select a template
        template = templates[0]
        
        # Generate question content based on type
        if question_type == QuestionType.CODE:
            content = f"""Write a function to {template.lower()}.

Problem Description:
Given an array of integers, implement a solution that meets the specified requirements.

Input Format:
- An array of integers
- Additional parameters as needed

Output Format:
- Return the expected result based on the problem

Examples:
Example 1:
Input: [specific example input]
Output: [expected output]
Explanation: [brief explanation]

Example 2:
Input: [another example input]
Output: [expected output]
Explanation: [brief explanation]

Constraints:
- Time Complexity: O(n) or appropriate complexity
- Space Complexity: O(1) or appropriate complexity
- Array length constraints
- Value constraints

Provide an efficient solution with proper time and space complexity analysis."""
        elif question_type == QuestionType.ESSAY:
            content = f"""Explain the concept of {template.lower()}.

Requirements:
- Provide a comprehensive explanation of the concept
- Include relevant examples and use cases
- Discuss implementation considerations and trade-offs
- Cover time and space complexity analysis
- Mention real-world applications where applicable

Your response should be detailed enough for a {difficulty.value} level student to understand and implement."""
        elif question_type == QuestionType.MULTIPLE_CHOICE:
            content = f"""Which of the following is the best approach for {template.lower()}?

A) [Option A description]
B) [Option B description]
C) [Option C description]
D) [Option D description]

Consider the following factors:
- Time complexity efficiency
- Space complexity optimization
- Code readability and maintainability
- Edge case handling
- Algorithm correctness

Select the most appropriate solution and explain your reasoning."""
        elif question_type == QuestionType.SINGLE_CHOICE:
            content = f"""What is the time complexity of {template.lower()}?

A) O(1)
B) O(log n)
C) O(n)
D) O(n²)

Explain your reasoning and provide a brief analysis of the algorithm."""
        elif question_type == QuestionType.ONE_WORD:
            content = f"""What data structure would be most efficient for {template.lower()}?

Provide the name of the most appropriate data structure and briefly explain why it's optimal for this use case."""
        else:
            content = f"""Solve the following {difficulty.value.lower()} level problem in {topic}:

Problem: {template}

Provide a complete solution including:
- Problem analysis
- Algorithm design
- Implementation details
- Time and space complexity analysis
- Test cases and edge cases"""
        
        # Calculate expected time and points based on difficulty and type
        expected_time = self.get_time_estimate(question_type, difficulty)
        points = self._get_default_points(difficulty)
        
        return Question(
            title=template,
            content=content,
            question_type=question_type,
            difficulty=difficulty,
            topic=topic,
            category=self._get_category_for_topic(topic),
            expected_time_minutes=expected_time,
            points=points,
            expected_keywords=self._get_default_keywords(topic, difficulty),
            tags=[topic, difficulty.value, question_type.value]
        )
    
    async def generate_question_bank(
        self, 
        topics: List[str], 
        difficulty_distribution: Dict[str, int],
        question_types: List[QuestionType] = None,
        student_context: Optional[Dict] = None
    ) -> List[Question]:
        """Generate a bank of questions using LLM for multiple topics"""
        
        if question_types is None:
            question_types = [QuestionType.CODE, QuestionType.ESSAY, QuestionType.MULTIPLE_CHOICE]
        
        questions = []
        
        for topic in topics:
            for difficulty, count in difficulty_distribution.items():
                for _ in range(count):
                    question_type = question_types[_ % len(question_types)]
                    question = await self.generate_question(
                        topic=topic,
                        difficulty=DifficultyLevel(difficulty),
                        question_type=question_type,
                        student_context=student_context
                    )
                    questions.append(question)
        
        return questions
    
    async def generate_adaptive_questions(
        self,
        student_id: str,
        current_level: str,
        weak_topics: List[str],
        strong_topics: List[str],
        target_count: int = 8
    ) -> List[Question]:
        """Generate adaptive questions based on student performance"""
        
        if not self.llm_service.is_available():
            # Fallback to basic generation
            return await self.generate_question_bank(
                topics=weak_topics + strong_topics,
                difficulty_distribution={"Beginner": 3, "Intermediate": 3, "Advanced": 2}
            )
        
        system_message = """You are an expert DSA tutor creating personalized questions. 
Generate questions that address the student's specific learning needs and current skill level."""

        prompt = f"""
Create {target_count} personalized DSA questions for a student with the following profile:

Current Level: {current_level}
Topics needing improvement: {', '.join(weak_topics)}
Strong topics: {', '.join(strong_topics)}

Requirements:
- Focus more questions on weak topics
- Include a mix of difficulty levels appropriate for {current_level}
- Ensure questions help build confidence in weak areas
- Provide variety in question types (coding, conceptual, problem-solving)
- Each question should have clear learning objectives

For each question, provide:
1. Topic focus
2. Difficulty level
3. Question type
4. Learning objective
5. Estimated completion time
6. Point value

Create questions that will help this student progress effectively.
"""
        
        response = await self.llm_service.generate_response(
            prompt, system_message=system_message, max_tokens=3000
        )
        
        # Parse the response and create questions
        # This is a simplified parsing - in production you'd want more robust parsing
        questions = []
        # Implementation would parse the LLM response and create Question objects
        
        return questions
    
    def _get_default_time(self, difficulty: DifficultyLevel) -> int:
        """Get default time estimate for difficulty level"""
        time_points = {
            DifficultyLevel.BEGINNER: 15,
            DifficultyLevel.INTERMEDIATE: 25,
            DifficultyLevel.ADVANCED: 40
        }
        return time_points.get(difficulty, 20)
    
    def _get_default_points(self, difficulty: DifficultyLevel) -> int:
        """Get default points for difficulty level"""
        points = {
            DifficultyLevel.BEGINNER: 10,
            DifficultyLevel.INTERMEDIATE: 15,
            DifficultyLevel.ADVANCED: 20
        }
        return points.get(difficulty, 12)
    
    def _get_default_keywords(self, topic: str, difficulty: DifficultyLevel) -> List[str]:
        """Get default expected keywords for evaluation"""
        keywords = {
            "Arrays": {
                DifficultyLevel.BEGINNER: ["loop", "index", "element"],
                DifficultyLevel.INTERMEDIATE: ["two-pointer", "sliding-window", "prefix-sum"],
                DifficultyLevel.ADVANCED: ["segment-tree", "sparse-table", "binary-search"]
            },
            "Linked Lists": {
                DifficultyLevel.BEGINNER: ["node", "pointer", "next"],
                DifficultyLevel.INTERMEDIATE: ["fast-slow", "merge", "reverse"],
                DifficultyLevel.ADVANCED: ["cycle-detection", "floyd-cycle", "random-pointer"]
            }
        }
        
        return keywords.get(topic, {}).get(difficulty, [topic.lower()])
    
    def _get_category_for_topic(self, topic: str) -> str:
        """Get category for a given topic"""
        categories = {
            "Arrays": "Data Structures",
            "Linked Lists": "Data Structures", 
            "Trees": "Data Structures",
            "Graphs": "Data Structures",
            "Sorting": "Algorithms",
            "Searching": "Algorithms",
            "Dynamic Programming": "Algorithms",
            "Greedy": "Algorithms"
        }
        return categories.get(topic, "Data Structures")
    
    def get_question_type_for_difficulty(self, difficulty: DifficultyLevel, question_index: int, total_questions: int) -> QuestionType:
        """Get appropriate question type based on difficulty and position"""
        distribution = self.question_type_distribution.get(difficulty.value, self.question_type_distribution["Beginner"])
        
        # Create a balanced distribution
        if question_index < total_questions * distribution[QuestionType.CODE]:
            return QuestionType.CODE
        elif question_index < total_questions * (distribution[QuestionType.CODE] + distribution[QuestionType.MULTIPLE_CHOICE]):
            return QuestionType.MULTIPLE_CHOICE
        elif question_index < total_questions * (distribution[QuestionType.CODE] + distribution[QuestionType.MULTIPLE_CHOICE] + distribution[QuestionType.SINGLE_CHOICE]):
            return QuestionType.SINGLE_CHOICE
        elif question_index < total_questions * (distribution[QuestionType.CODE] + distribution[QuestionType.MULTIPLE_CHOICE] + distribution[QuestionType.SINGLE_CHOICE] + distribution[QuestionType.ESSAY]):
            return QuestionType.ESSAY
        else:
            return QuestionType.ONE_WORD
    
    def get_time_estimate(self, question_type: QuestionType, difficulty: DifficultyLevel) -> int:
        """Get time estimate for a specific question type and difficulty"""
        return self.time_estimates.get(question_type, {}).get(difficulty, 20)
