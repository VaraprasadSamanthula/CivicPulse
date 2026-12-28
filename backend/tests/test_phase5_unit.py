"""Offline unit tests for Phase 5 deterministic priority engine and lifecycle state machine."""

from datetime import datetime, timedelta, timezone
import uuid

import pytest

from app.models.complaint import Complaint
from app.models.enums import ComplaintPriority, ComplaintStatus, UserRole
from app.models.user import User
from app.schemas.phase5 import WorkerDashboardResponse
from app.services.lifecycle import LifecycleTransitionError, validate_and_apply_transition
from app.services.priority import calculate_priority_score, map_score_to_priority


class _FakeSession:
    """Minimal session stub capturing added StatusHistory rows offline."""

    def __init__(self) -> None:
        self.added: list[object] = []

    def add(self, obj: object) -> None:
        self.added.append(obj)


def test_priority_scoring_is_deterministic_severity_independent_and_support_bounded() -> None:
    """Safety/severity drives priority without letting popularity override severity."""
    now = datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc)

    # Low category + unconfirmed + 0 support -> LOW
    low_res = calculate_priority_score(
        category_weight=15,
        confirmed_severity=None,
        support_count=0,
        created_at=now,
        due_at=now + timedelta(hours=120),
        target_resolution_hours=120,
        status=ComplaintStatus.REPORTED.value,
        reopened_count=0,
        now_utc=now,
    )
    assert low_res.score == 22
    assert low_res.suggested_priority == ComplaintPriority.LOW

    # Huge popularity (500 supporters) on same unconfirmed low issue only adds bounded +8 max
    popular_low = calculate_priority_score(
        category_weight=15,
        confirmed_severity=None,
        support_count=500,
        created_at=now,
        due_at=now + timedelta(hours=120),
        target_resolution_hours=120,
        status=ComplaintStatus.REPORTED.value,
        reopened_count=0,
        now_utc=now,
    )
    assert popular_low.score - low_res.score == 8
    assert popular_low.suggested_priority == ComplaintPriority.MEDIUM
    assert popular_low.breakdown["factors"]["community_support"]["max"] == 8

    # Critical safety issue with ZERO supporters + overdue + reopened reaches CRITICAL
    critical_zero_support = calculate_priority_score(
        category_weight=30,
        confirmed_severity=ComplaintPriority.CRITICAL.value,
        support_count=0,
        created_at=now - timedelta(hours=80),
        due_at=now - timedelta(hours=5),
        target_resolution_hours=48,
        status=ComplaintStatus.REOPENED.value,
        reopened_count=1,
        now_utc=now,
    )
    assert critical_zero_support.score >= 75
    assert critical_zero_support.suggested_priority == ComplaintPriority.CRITICAL
    assert critical_zero_support.breakdown["factors"]["impact_and_target"]["is_overdue"] is True
    assert critical_zero_support.breakdown["factors"]["reopened_factor"]["score"] == 5

    # Aging increases score cleanly (+3 per day capped at 12)
    aged = calculate_priority_score(
        category_weight=25,
        confirmed_severity=ComplaintPriority.MEDIUM.value,
        support_count=0,
        created_at=now - timedelta(days=5),
        due_at=now + timedelta(days=2),
        target_resolution_hours=72,
        status=ComplaintStatus.UNDER_REVIEW.value,
        reopened_count=0,
        now_utc=now,
    )
    assert aged.breakdown["factors"]["complaint_age"]["score"] == 12
    assert map_score_to_priority(75) == ComplaintPriority.CRITICAL


def test_lifecycle_transition_matrix_enforces_valid_paths_and_roles() -> None:
    """Centralized state machine rejects invalid transitions and unauthorized roles."""
    citizen = User(id=uuid.uuid4(), full_name="Cit", email="c@e.com", password_hash="x", role=UserRole.CITIZEN.value)
    worker = User(id=uuid.uuid4(), full_name="Wrk", email="w@e.com", password_hash="x", role=UserRole.FIELD_WORKER.value)
    admin = User(id=uuid.uuid4(), full_name="Adm", email="a@e.com", password_hash="x", role=UserRole.ADMIN.value)

    complaint = Complaint(
        id=uuid.uuid4(),
        reference_code="CP-2026-000999",
        citizen_id=citizen.id,
        category_id=uuid.uuid4(),
        title="Test issue",
        description="Test issue long description",
        status=ComplaintStatus.REPORTED.value,
        priority=ComplaintPriority.MEDIUM.value,
        location="POINT(78.48 17.38)",
    )
    db = _FakeSession()

    # Citizen cannot change official status
    with pytest.raises(LifecycleTransitionError) as exc_role:
        validate_and_apply_transition(
            db,  # type: ignore[arg-type]
            complaint=complaint,
            new_status=ComplaintStatus.UNDER_REVIEW,
            actor=citizen,
        )
    assert exc_role.value.status_code == 403

    # Cannot jump directly REPORTED -> RESOLVED
    with pytest.raises(LifecycleTransitionError) as exc_jump:
        validate_and_apply_transition(
            db,  # type: ignore[arg-type]
            complaint=complaint,
            new_status=ComplaintStatus.RESOLVED,
            actor=admin,
        )
    assert exc_jump.value.status_code == 400

    # Valid Admin REPORTED -> UNDER_REVIEW -> ASSIGNED
    validate_and_apply_transition(
        db,  # type: ignore[arg-type]
        complaint=complaint,
        new_status=ComplaintStatus.UNDER_REVIEW,
        actor=admin,
    )
    validate_and_apply_transition(
        db,  # type: ignore[arg-type]
        complaint=complaint,
        new_status=ComplaintStatus.ASSIGNED,
        actor=admin,
    )

    # Worker starts task ASSIGNED -> IN_PROGRESS -> PENDING_VERIFICATION
    validate_and_apply_transition(
        db,  # type: ignore[arg-type]
        complaint=complaint,
        new_status=ComplaintStatus.IN_PROGRESS,
        actor=worker,
    )
    validate_and_apply_transition(
        db,  # type: ignore[arg-type]
        complaint=complaint,
        new_status=ComplaintStatus.PENDING_VERIFICATION,
        actor=worker,
    )

    # Worker cannot verify own work
    with pytest.raises(LifecycleTransitionError) as exc_self_verif:
        validate_and_apply_transition(
            db,  # type: ignore[arg-type]
            complaint=complaint,
            new_status=ComplaintStatus.RESOLVED,
            actor=worker,
        )
    assert exc_self_verif.value.status_code == 403

    # Admin approves PENDING_VERIFICATION -> RESOLVED -> REOPENED
    validate_and_apply_transition(
        db,  # type: ignore[arg-type]
        complaint=complaint,
        new_status=ComplaintStatus.RESOLVED,
        actor=admin,
    )
    assert complaint.resolved_at is not None
    validate_and_apply_transition(
        db,  # type: ignore[arg-type]
        complaint=complaint,
        new_status=ComplaintStatus.REOPENED,
        actor=admin,
    )
    assert len(db.added) == 6


def test_worker_dashboard_response_supports_department_name() -> None:
    """WorkerDashboardResponse serializes optional department_name safely."""
    summary = WorkerDashboardResponse(
        department_name="Stormwater & Drainage",
        assigned_complaints=2,
        pending_tasks=1,
        in_progress_tasks=1,
        awaiting_verification_tasks=0,
        completed_tasks=3,
        overdue_tasks=0,
        active_tasks=[],
    )
    assert summary.department_name == "Stormwater & Drainage"
