"""Safe cleanup utility for expired and revoked CivicPulse sessions."""

from datetime import datetime, timezone

from sqlalchemy import delete, or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import DatabaseNotConfiguredError, session_scope
from app.models.session import Session as SessionModel


def cleanup_expired_or_revoked_sessions(
    db: Session,
    *,
    now: datetime | None = None,
) -> int:
    """Delete expired or revoked rows from civicpulse.sessions and return deleted count."""
    cutoff = now or datetime.now(timezone.utc)
    stmt = delete(SessionModel).where(
        or_(
            SessionModel.expires_at <= cutoff,
            SessionModel.revoked_at.is_not(None),
        )
    )
    result = db.execute(stmt)
    return int(result.rowcount or 0)


def main() -> int:
    """CLI entrypoint for purging expired/revoked database sessions."""
    settings = get_settings()
    try:
        with session_scope(settings) as session:
            deleted = cleanup_expired_or_revoked_sessions(session)
    except DatabaseNotConfiguredError as exc:
        print(f"Session cleanup skipped: {exc}")
        return 1

    print(f"Session cleanup completed: removed {deleted} expired or revoked session(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
