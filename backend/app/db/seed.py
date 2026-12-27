"""Idempotent reference seed data loader for CivicPulse departments and categories."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import DatabaseNotConfiguredError, session_scope
from app.models.category import Category
from app.models.department import Department

DEFAULT_DEPARTMENTS: tuple[tuple[str, str], ...] = (
    (
        "Roads & Public Works",
        "Maintains municipal roads, pavements, bridges, and public civic structures.",
    ),
    (
        "Sanitation & Solid Waste",
        "Handles municipal waste collection, street sweeping, and public cleanliness.",
    ),
    (
        "Stormwater & Drainage",
        "Maintains storm drains, sewer lines, and urban flood prevention infrastructure.",
    ),
    (
        "Street Lighting & Electrical",
        "Repairs and maintains public streetlights, poles, and municipal electrical fixtures.",
    ),
    (
        "Water Supply & Distribution",
        "Maintains municipal potable water pipelines, valves, and public supply points.",
    ),
    (
        "General Civic Operations",
        "Handles cross-departmental civic complaints and general municipal triage.",
    ),
)

DEFAULT_CATEGORIES: tuple[tuple[str, str, str, str, int, int, bool], ...] = (
    (
        "Potholes and Road Damage",
        "గుంతలు మరియు రహదారి నష్టం",
        "Damaged road surfaces, potholes, sunken manholes, or broken pedestrian pavements.",
        "Roads & Public Works",
        25,
        72,
        True,
    ),
    (
        "Garbage and Waste Management",
        "చెత్త మరియు వ్యర్థాల నిర్వహణ",
        "Uncollected garbage, overflowing bins, or illegal dumping in public areas.",
        "Sanitation & Solid Waste",
        22,
        48,
        True,
    ),
    (
        "Drainage and Sewage",
        "మురుగునీటి మరియు డ్రైనేజీ సమస్యలు",
        "Blocked storm drains, overflowing sewage lines, or persistent waterlogging.",
        "Stormwater & Drainage",
        28,
        48,
        True,
    ),
    (
        "Streetlight Problems",
        "వీధి దీపాల సమస్యలు",
        "Non-functional streetlights, flickering lamps, or damaged streetlamp poles.",
        "Street Lighting & Electrical",
        24,
        72,
        True,
    ),
    (
        "Water Supply Issues",
        "త్రాగునీటి సరఫరా సమస్యలు",
        "Leaking water mains, contaminated supply, or prolonged municipal water outages.",
        "Water Supply & Distribution",
        30,
        48,
        True,
    ),
    (
        "Public Infrastructure Damage",
        "ప్రజా మౌలిక సదుపాయాల నష్టం",
        "Damaged public parks, signage, railings, bus shelters, or civic amenities.",
        "Roads & Public Works",
        20,
        96,
        True,
    ),
    (
        "Others",
        "ఇతర పౌర సమస్యలు",
        "Other civic issues requiring municipal inspection and routing.",
        "General Civic Operations",
        15,
        120,
        False,
    ),
)


@dataclass(frozen=True)
class SeedResult:
    """Summary of an idempotent reference data seed execution."""

    departments_created: int
    departments_existing: int
    categories_created: int
    categories_existing: int


def seed_reference_data(session: Session) -> SeedResult:
    """Insert missing default departments and categories without duplicating existing rows."""
    existing_departments = {
        dept.name: dept
        for dept in session.execute(select(Department)).scalars().all()
    }

    departments_created = 0
    departments_existing = len(existing_departments)

    for name, description in DEFAULT_DEPARTMENTS:
        if name not in existing_departments:
            department = Department(name=name, description=description, is_active=True)
            session.add(department)
            existing_departments[name] = department
            departments_created += 1

    # Flush newly created departments so their UUID primary keys are available for category FKs.
    if departments_created > 0:
        session.flush()

    existing_categories = {
        cat.name: cat
        for cat in session.execute(select(Category)).scalars().all()
    }

    categories_created = 0
    categories_existing = len(existing_categories)

    for name, name_te, description, department_name, weight, hours, req_photo in DEFAULT_CATEGORIES:
        if name not in existing_categories:
            default_department = existing_departments.get(department_name)
            category = Category(
                name=name,
                name_te=name_te,
                description=description,
                default_department_id=default_department.id if default_department else None,
                default_severity_weight=weight,
                target_resolution_hours=hours,
                requires_resolution_photo=req_photo,
                is_active=True,
            )
            session.add(category)
            existing_categories[name] = category
            categories_created += 1

    return SeedResult(
        departments_created=departments_created,
        departments_existing=departments_existing,
        categories_created=categories_created,
        categories_existing=categories_existing,
    )


def main() -> int:
    """CLI entrypoint for seeding CivicPulse reference data."""
    settings = get_settings()
    try:
        with session_scope(settings) as session:
            result = seed_reference_data(session)
    except DatabaseNotConfiguredError as exc:
        print(f"Seed skipped: {exc}")
        return 1

    print(
        "Seed completed: "
        f"departments(created={result.departments_created}, existing={result.departments_existing}), "
        f"categories(created={result.categories_created}, existing={result.categories_existing})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
