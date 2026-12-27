"""Deterministic, explainable smart priority scoring engine (v1.0, 0-100 scale)."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.models.enums import ComplaintPriority, ComplaintStatus

RULE_VERSION = "v1.0"

_CONFIRMED_SEVERITY_POINTS: dict[str, int] = {
    ComplaintPriority.LOW.value: 5,
    ComplaintPriority.MEDIUM.value: 15,
    ComplaintPriority.HIGH.value: 24,
    ComplaintPriority.CRITICAL.value: 30,
}


@dataclass(frozen=True)
class PriorityCalculationResult:
    """Normalized priority score, recommended priority band, and auditable factor breakdown."""

    score: int
    suggested_priority: ComplaintPriority
    breakdown: dict[str, Any]


def map_score_to_priority(score: int) -> ComplaintPriority:
    """Map normalized 0-100 score onto official priority levels."""
    if score >= 75:
        return ComplaintPriority.CRITICAL
    if score >= 52:
        return ComplaintPriority.HIGH
    if score >= 28:
        return ComplaintPriority.MEDIUM
    return ComplaintPriority.LOW


def calculate_priority_score(
    *,
    category_weight: int,
    confirmed_severity: str | None,
    support_count: int,
    created_at: datetime,
    due_at: datetime | None,
    target_resolution_hours: int,
    status: str,
    reopened_count: int,
    now_utc: datetime | None = None,
) -> PriorityCalculationResult:
    """Compute explainable 0-100 score without external AI APIs or uncontrolled support inflation."""
    reference_now = now_utc or datetime.now(timezone.utc)
    created_aware = (
        created_at if created_at.tzinfo is not None else created_at.replace(tzinfo=timezone.utc)
    )
    age_hours = max(0.0, (reference_now - created_aware).total_seconds() / 3600.0)

    # 1. Category base severity (0-30)
    category_score = max(0, min(30, int(category_weight)))

    # 2. Admin-confirmed severity (0-30); unconfirmed reports remain provisional (5)
    severity_score = (
        _CONFIRMED_SEVERITY_POINTS.get(confirmed_severity, 5)
        if confirmed_severity
        else 5
    )

    # 3. Resolution target urgency & overdue impact (0-15)
    safe_target_hours = max(1, int(target_resolution_hours))
    target_base = 6 if safe_target_hours <= 48 else 4 if safe_target_hours <= 72 else 2
    overdue_bonus = 0
    is_overdue = False
    if due_at is not None and status not in {
        ComplaintStatus.RESOLVED.value,
        ComplaintStatus.CLOSED.value,
        ComplaintStatus.REJECTED.value,
        ComplaintStatus.DUPLICATE.value,
    }:
        due_aware = due_at if due_at.tzinfo is not None else due_at.replace(tzinfo=timezone.utc)
        if reference_now > due_aware:
            is_overdue = True
            overdue_bonus = 9
        elif age_hours >= safe_target_hours * 0.75:
            overdue_bonus = 5
    impact_score = min(15, target_base + overdue_bonus)

    # 4. Complaint age escalation (0-12, +3 per full day up to 4 days)
    age_score = min(12, int(age_hours // 24) * 3)

    # 5. Bounded community support influence (0-8 cap so popularity never overrides safety)
    support_score = min(8, max(0, int(support_count)) * 2)

    # 6. Reopened accountability bonus (0-5)
    reopened_bonus = (
        5
        if (reopened_count > 0 or status == ComplaintStatus.REOPENED.value)
        else 0
    )

    total_score = max(
        0,
        min(
            100,
            category_score
            + severity_score
            + impact_score
            + age_score
            + support_score
            + reopened_bonus,
        ),
    )
    suggested = map_score_to_priority(total_score)

    breakdown: dict[str, Any] = {
        "rule_version": RULE_VERSION,
        "total_score": total_score,
        "suggested_priority": suggested.value,
        "factors": {
            "category_severity": {"score": category_score, "max": 30},
            "confirmed_severity": {
                "score": severity_score,
                "max": 30,
                "confirmed_level": confirmed_severity or "UNCONFIRMED_PROVISIONAL",
            },
            "impact_and_target": {
                "score": impact_score,
                "max": 15,
                "target_resolution_hours": safe_target_hours,
                "is_overdue": is_overdue,
            },
            "complaint_age": {
                "score": age_score,
                "max": 12,
                "age_hours": round(age_hours, 1),
            },
            "community_support": {
                "score": support_score,
                "max": 8,
                "support_count": int(support_count),
            },
            "reopened_factor": {
                "score": reopened_bonus,
                "max": 5,
                "reopened_count": int(reopened_count),
            },
        },
        "calculated_at": reference_now.isoformat(),
    }

    return PriorityCalculationResult(
        score=total_score,
        suggested_priority=suggested,
        breakdown=breakdown,
    )
