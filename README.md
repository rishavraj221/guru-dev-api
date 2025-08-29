# 🧘‍♂️ Guru Student API

An AI-powered adaptive learning system that acts as a personal tutor (Guru) for DSA students. The system generates personalized daily question papers, evaluates answers, tracks progress using forgetting curves, and adapts difficulty levels based on student performance.

## 🚀 Features

### Core Learning System
- **Adaptive Question Generation**: AI-powered question generation based on student level and performance
- **Personalized Daily Papers**: Custom question sets designed for 4-5 hour completion
- **Smart Difficulty Progression**: Automatic difficulty adjustment based on mastery levels
- **Forgetting Curve Implementation**: Ebbinghaus forgetting curve for optimal revision scheduling
- **Topic Coverage Management**: Ensures all topics are covered within 14-day cycles

### Question Types
- **Multiple Choice Questions**: Single and multiple correct answers
- **Coding Problems**: Algorithm and data structure implementation
- **Essay Questions**: Conceptual understanding and explanations
- **One-word Answers**: Quick concept checks
- **True/False**: Basic concept validation

### Progress Tracking
- **Topic-specific Scoring**: Individual scores for Arrays, Linked Lists, Trees, etc.
- **Performance Analytics**: Detailed progress reports and trends
- **Streak Tracking**: Daily practice consistency monitoring
- **Learning Recommendations**: Personalized study path suggestions
- **Performance Comparison**: Benchmark against average student performance

### Adaptive Intelligence
- **Performance-based Adaptation**: Adjusts question difficulty based on scores
- **Revision Prioritization**: Automatically identifies topics needing review
- **Workload Balancing**: Mix of easy, medium, and hard questions
- **Time Management**: Questions designed for optimal completion time

## 🏗️ Architecture

```
app/
├── models/           # Data models and schemas
├── services/         # Business logic services
├── routes/           # API endpoints
├── helpers/          # Database and configuration helpers
└── main.py          # FastAPI application entry point
```

### Core Services
- **QuestionGenerator**: AI-powered question creation
- **AnswerEvaluator**: Intelligent answer assessment
- **ScoreManager**: Progress tracking with forgetting curves
- **PaperGenerator**: Daily paper creation and optimization

## 🛠️ Technology Stack

- **Backend**: FastAPI (Python 3.13+)
- **Database**: MongoDB with Motor (async driver)
- **Validation**: Pydantic models
- **Authentication**: JWT (planned for future)
- **Documentation**: Auto-generated OpenAPI/Swagger docs

## 📋 Prerequisites

- Python 3.13+
- MongoDB instance
- uv package manager (recommended)

## 🚀 Quick Start

### 1. Install Dependencies
```bash
# Using uv (recommended)
uv sync

# Or using pip
pip install -r requirements.txt
```

### 2. Environment Setup
Create a `.env` file in the root directory:
```env
# MongoDB Configuration
MONGODB_URL=mongodb://localhost:27017
DATABASE_NAME=guru_student_db

# API Configuration
API_TITLE=Guru Student API
API_VERSION=1.0.0
DEBUG=true

# JWT Configuration (for future use)
JWT_SECRET=your-secret-key-here
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=30
```

### 3. Start MongoDB
```bash
# Local MongoDB
mongod

# Or using Docker
docker run -d -p 27017:27017 --name mongodb mongo:latest
```

### 4. Run the Application
```bash
# Using uv
uv run main.py

# Or directly with Python
python main.py
```

The API will be available at:
- **API**: http://localhost:8000
- **Documentation**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## 📚 API Endpoints

### Students
- `POST /api/v1/students/` - Create new student
- `GET /api/v1/students/` - List all students
- `GET /api/v1/students/{id}` - Get student details
- `PUT /api/v1/students/{id}` - Update student
- `DELETE /api/v1/students/{id}` - Delete student
- `GET /api/v1/students/{id}/profile` - Get learning profile

### Daily Papers
- `POST /api/v1/daily-papers/generate/{student_id}` - Generate daily paper
- `GET /api/v1/daily-papers/{student_id}/today` - Get today's paper
- `GET /api/v1/daily-papers/{student_id}/history` - Get paper history
- `PUT /api/v1/daily-papers/{paper_id}/complete` - Mark paper completed
- `GET /api/v1/daily-papers/{paper_id}/questions` - Get paper questions
- `GET /api/v1/daily-papers/{paper_id}/status` - Get paper status

### Questions
- `POST /api/v1/questions/` - Create question
- `GET /api/v1/questions/` - List questions with filters
- `GET /api/v1/questions/{id}` - Get question details
- `PUT /api/v1/questions/{id}` - Update question
- `DELETE /api/v1/questions/{id}` - Delete question
- `POST /api/v1/questions/generate` - Generate questions
- `GET /api/v1/questions/topics/list` - List available topics
- `GET /api/v1/questions/difficulty-stats` - Difficulty statistics
- `GET /api/v1/questions/search` - Search questions

### Answers
- `POST /api/v1/answers/` - Submit answer
- `POST /api/v1/answers/{id}/evaluate` - Evaluate answer
- `GET /api/v1/answers/{id}` - Get answer details
- `GET /api/v1/answers/paper/{paper_id}` - Get paper answers
- `GET /api/v1/answers/student/{student_id}/recent` - Get recent answers
- `PUT /api/v1/answers/{id}` - Update answer
- `DELETE /api/v1/answers/{id}` - Delete answer
- `POST /api/v1/answers/batch-evaluate/{paper_id}` - Batch evaluate

### Progress Tracking
- `GET /api/v1/progress/{student_id}/summary` - Progress summary
- `GET /api/v1/progress/{student_id}/scores` - Score history
- `GET /api/v1/progress/{student_id}/topic-analysis` - Topic performance
- `GET /api/v1/progress/{student_id}/forgetting-curve` - Retention analysis
- `GET /api/v1/progress/{student_id}/recommendations` - Learning recommendations
- `GET /api/v1/progress/{student_id}/streak` - Practice streak
- `GET /api/v1/progress/{student_id}/comparison` - Performance comparison

## 🧠 How It Works

### 1. Student Assessment
- Guru evaluates student's current knowledge level
- Generates basic questions to test prerequisite understanding
- Adjusts difficulty based on performance

### 2. Daily Paper Generation
- Creates personalized question sets for 4-5 hour completion
- Balances difficulty levels (Beginner/Intermediate/Advanced)
- Ensures topic coverage and revision needs
- Optimizes for student's current level and learning pace

### 3. Answer Evaluation
- AI-powered assessment of student responses
- Provides detailed feedback and scoring
- Identifies areas for improvement
- Tracks progress over time

### 4. Adaptive Learning
- Monitors topic mastery levels
- Applies forgetting curve for optimal revision timing
- Adjusts difficulty progression automatically
- Generates personalized learning recommendations

### 5. Progress Analytics
- Comprehensive performance tracking
- Topic-specific scoring and trends
- Streak monitoring and motivation
- Benchmark comparisons

## 🔧 Configuration

### Difficulty Thresholds
```python
difficulty_thresholds = {
    "Beginner": {"promote": 0.8, "demote": 0.4},
    "Intermediate": {"promote": 0.75, "demote": 0.35},
    "Advanced": {"promote": 0.7, "demote": 0.3}
}
```

### Forgetting Curve Parameters
```python
forgetting_curve_params = {
    "initial_retention": 1.0,
    "decay_rate": 0.1,
    "half_life_days": 1.0
}
```

### Paper Configuration
```python
target_hours = 4.0
max_questions = 12
min_questions = 6
topic_cycle_days = 14
```

## 🧪 Testing

### Manual Testing
1. Create a student using the API
2. Generate a daily paper
3. Submit answers to questions
4. Evaluate answers
5. Check progress and recommendations

### API Testing
- Use the interactive Swagger docs at `/docs`
- Test endpoints with sample data
- Verify response formats and error handling

## 🚧 Future Enhancements

- **LLM Integration**: Connect to OpenAI/GPT for advanced question generation
- **Authentication**: JWT-based user authentication and authorization
- **Real-time Updates**: WebSocket support for live progress updates
- **Mobile App**: React Native mobile application
- **Analytics Dashboard**: Advanced visualization and reporting
- **Multi-language Support**: Support for different programming languages
- **Collaborative Learning**: Group study sessions and peer learning
- **Gamification**: Points, badges, and leaderboards

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

For support and questions:
- Create an issue in the repository
- Check the API documentation at `/docs`
- Review the code examples and models

## 🙏 Acknowledgments

- Inspired by adaptive learning systems and spaced repetition techniques
- Built with modern Python async patterns and FastAPI
- Designed for scalability and maintainability

---

**Happy Learning! 🎓**
