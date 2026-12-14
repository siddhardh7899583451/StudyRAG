"""Custom exception hierarchy for StudyRAG."""
from fastapi import HTTPException, status


class StudyRAGError(Exception):
    """Base application exception."""

    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class ValidationError(StudyRAGError):
    def __init__(self, message: str):
        super().__init__(message, status.HTTP_400_BAD_REQUEST)


class SecurityViolationError(StudyRAGError):
    def __init__(self, message: str):
        super().__init__(message, status.HTTP_403_FORBIDDEN)


class NotFoundError(StudyRAGError):
    def __init__(self, message: str):
        super().__init__(message, status.HTTP_404_NOT_FOUND)


class DuplicateDocumentError(StudyRAGError):
    def __init__(self, message: str):
        super().__init__(message, status.HTTP_409_CONFLICT)


class RateLimitExceededError(StudyRAGError):
    def __init__(self, message: str = "Rate limit exceeded. Please wait before retrying."):
        super().__init__(message, status.HTTP_429_TOO_MANY_REQUESTS)


def to_http_exception(exc: StudyRAGError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.message)
