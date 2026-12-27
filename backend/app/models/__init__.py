"""SQLAlchemy ORM model registry for CivicPulse."""

from app.db.base import Base
from app.models.assignment import Assignment
from app.models.audit_log import AuditLog
from app.models.category import Category
from app.models.complaint import Complaint
from app.models.complaint_feedback import ComplaintFeedback
from app.models.complaint_image import ComplaintImage
from app.models.complaint_support import ComplaintSupport
from app.models.department import Department
from app.models.enums import (
    ComplaintPriority,
    ComplaintStatus,
    ImagePurpose,
    ReopenRequestStatus,
    ResolutionSubmissionStatus,
    UserRole,
)
from app.models.notification import Notification
from app.models.reopen_request import ReopenRequest
from app.models.resolution_submission import ResolutionSubmission
from app.models.session import Session
from app.models.status_history import StatusHistory
from app.models.user import User

__all__ = [
    "Assignment",
    "AuditLog",
    "Base",
    "Category",
    "Complaint",
    "ComplaintFeedback",
    "ComplaintImage",
    "ComplaintPriority",
    "ComplaintStatus",
    "ComplaintSupport",
    "Department",
    "ImagePurpose",
    "Notification",
    "ReopenRequest",
    "ReopenRequestStatus",
    "ResolutionSubmission",
    "ResolutionSubmissionStatus",
    "Session",
    "StatusHistory",
    "User",
    "UserRole",
]
