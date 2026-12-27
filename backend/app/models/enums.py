"""Domain enumerations for CivicPulse database models."""

from enum import StrEnum


class UserRole(StrEnum):
    """Supported application user roles."""

    CITIZEN = "citizen"
    ADMIN = "admin"
    FIELD_WORKER = "field_worker"


class ComplaintStatus(StrEnum):
    """Lifecycle states of a civic complaint."""

    REPORTED = "REPORTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"
    REOPENED = "REOPENED"
    REJECTED = "REJECTED"
    DUPLICATE = "DUPLICATE"


class ComplaintPriority(StrEnum):
    """Priority severity levels for civic complaints."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ImagePurpose(StrEnum):
    """Purpose classification for stored complaint photographs."""

    REPORTED_EVIDENCE = "REPORTED_EVIDENCE"
    RESOLUTION_EVIDENCE = "RESOLUTION_EVIDENCE"


class ResolutionSubmissionStatus(StrEnum):
    """Review lifecycle states for worker resolution submissions."""

    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class ReopenRequestStatus(StrEnum):
    """Administrative review states for citizen reopening requests."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
