from .students import router as students_router
from .daily_papers import router as daily_papers_router
from .questions import router as questions_router
from .answers import router as answers_router
from .progress import router as progress_router

__all__ = [
    "students_router", "daily_papers_router", "questions_router", 
    "answers_router", "progress_router"
]
