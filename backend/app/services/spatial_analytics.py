"""PostGIS spatial intelligence: privacy-preserving hotspot clustering and area trends."""

from __future__ import annotations

from datetime import date, datetime, timezone
import hashlib
import uuid

from geoalchemy2 import Geography, Geometry
from sqlalchemy import case, cast, func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.category import Category
from app.models.complaint import Complaint
from app.schemas.analytics import (
    HotspotAnalyticsResponse,
    HotspotAreaSummary,
    HotspotCategoryBreakdown,
    HotspotClusterItem,
)
from app.services.analytics import (
    ACTIVE_LIFECYCLE_STATUSES,
    EXCLUDED_STATUSES,
    RESOLVED_EQUIVALENT_STATUSES,
    resolve_analytics_filters,
)
from app.services.complaints import DomainError

MIN_BBOX_SPAN_DEGREES = 0.005  # ~550 m minimum span prevents single-house micro-bbox differencing
MAX_BBOX_SPAN_DEGREES = 10.0  # Bound area queries so PostGIS never runs unbounded global scans


def validate_bounding_box(
    *,
    min_lat: float | None,
    max_lat: float | None,
    min_lon: float | None,
    max_lon: float | None,
) -> tuple[float, float, float, float] | None:
    """Validate optional geographic bounding box and enforce safe anti-differencing bounds."""
    bounds = (min_lat, max_lat, min_lon, max_lon)
    if all(v is None for v in bounds):
        return None
    if any(v is None for v in bounds):
        raise DomainError(
            "All bounding box parameters (min_lat, max_lat, min_lon, max_lon) must be provided together.",
            status_code=400,
        )

    assert min_lat is not None and max_lat is not None and min_lon is not None and max_lon is not None
    if not (-90.0 <= min_lat <= 90.0 and -90.0 <= max_lat <= 90.0):
        raise DomainError("Latitude bounds must be between -90 and 90.", status_code=400)
    if not (-180.0 <= min_lon <= 180.0 and -180.0 <= max_lon <= 180.0):
        raise DomainError("Longitude bounds must be between -180 and 180.", status_code=400)
    if min_lat >= max_lat or min_lon >= max_lon:
        raise DomainError(
            "Bounding box min coordinates must be strictly smaller than max coordinates.",
            status_code=400,
        )

    lat_span = max_lat - min_lat
    lon_span = max_lon - min_lon
    if lat_span < MIN_BBOX_SPAN_DEGREES or lon_span < MIN_BBOX_SPAN_DEGREES:
        raise DomainError(
            f"Bounding box span must be at least {MIN_BBOX_SPAN_DEGREES} degrees (~550m) to protect reporter privacy.",
            status_code=400,
        )
    if lat_span > MAX_BBOX_SPAN_DEGREES or lon_span > MAX_BBOX_SPAN_DEGREES:
        raise DomainError(
            f"Bounding box span cannot exceed {MAX_BBOX_SPAN_DEGREES} degrees.",
            status_code=400,
        )

    return min_lat, max_lat, min_lon, max_lon


def _round_coord(val: float) -> float:
    """Coarsen centroid coordinates to 3 decimals (~110 m) for extra privacy hygiene."""
    return round(float(val), 3)


def get_spatial_hotspots(
    db: Session,
    settings: Settings,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    category_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    status_scope: str = "all",
    grid_size_meters: int | None = None,
    min_lat: float | None = None,
    max_lat: float | None = None,
    min_lon: float | None = None,
    max_lon: float | None = None,
) -> HotspotAnalyticsResponse:
    """Aggregate complaint locations into fixed-origin PostGIS grid clusters with small-group suppression."""
    if status_scope not in ("all", "active", "resolved"):
        raise DomainError("status_scope must be all, active, or resolved.", status_code=400)

    filters, start_dt, end_dt = resolve_analytics_filters(
        settings,
        date_from=date_from,
        date_to=date_to,
        category_id=category_id,
        department_id=department_id,
    )
    bbox = validate_bounding_box(
        min_lat=min_lat,
        max_lat=max_lat,
        min_lon=min_lon,
        max_lon=max_lon,
    )
    effective_grid_meters = grid_size_meters or settings.HOTSPOT_DEFAULT_GRID_METERS
    if not (250 <= effective_grid_meters <= 5000):
        raise DomainError("grid_size_meters must be between 250 and 5000.", status_code=400)

    min_cluster_size = settings.HOTSPOT_MIN_CLUSTER_SIZE
    now_utc = datetime.now(timezone.utc)

    base_conds: list[object] = [
        Complaint.created_at >= start_dt,
        Complaint.created_at < end_dt,
        Complaint.status.not_in(EXCLUDED_STATUSES),
    ]
    if category_id is not None:
        base_conds.append(Complaint.category_id == category_id)
    if department_id is not None:
        base_conds.append(Complaint.department_id == department_id)
    if status_scope == "active":
        base_conds.append(Complaint.status.in_(ACTIVE_LIFECYCLE_STATUSES))
    elif status_scope == "resolved":
        base_conds.append(Complaint.status.in_(RESOLVED_EQUIVALENT_STATUSES))

    if bbox is not None:
        b_min_lat, b_max_lat, b_min_lon, b_max_lon = bbox
        envelope_geog = cast(
            func.ST_MakeEnvelope(b_min_lon, b_min_lat, b_max_lon, b_max_lat, 4326),
            Geography,
        )
        base_conds.append(func.ST_Intersects(Complaint.location, envelope_geog))

    # Fixed origin snapping guarantees identical cell boundaries across filter queries
    # so different filter combinations cannot reconstruct suppressed sparse points.
    grid_deg = round(effective_grid_meters / 111_320.0, 6)
    geom_expr = cast(Complaint.location, Geometry)
    cell_geom = func.ST_SnapToGrid(geom_expr, 0.0, 0.0, grid_deg, grid_deg)
    cell_key = func.ST_AsText(cell_geom)

    # First aggregate all grid cells matching filters in PostgreSQL/PostGIS
    cell_rows = db.execute(
        select(
            cell_key.label("cell_key"),
            func.ST_Y(func.ST_Centroid(func.ST_Collect(geom_expr))).label("centroid_lat"),
            func.ST_X(func.ST_Centroid(func.ST_Collect(geom_expr))).label("centroid_lon"),
            func.count(Complaint.id).label("complaint_count"),
            func.count(
                case((Complaint.status.in_(ACTIVE_LIFECYCLE_STATUSES), 1))
            ).label("active_count"),
            func.count(
                case((Complaint.status.in_(RESOLVED_EQUIVALENT_STATUSES), 1))
            ).label("resolved_count"),
            func.count(
                case(
                    (
                        Complaint.status.in_(ACTIVE_LIFECYCLE_STATUSES)
                        & Complaint.due_at.is_not(None)
                        & (Complaint.due_at < now_utc),
                        1,
                    )
                )
            ).label("overdue_count"),
        )
        .where(*base_conds)
        .group_by(cell_key)
        .order_by(func.count(Complaint.id).desc())
    ).all()

    visible_rows = [row for row in cell_rows if int(row.complaint_count or 0) >= min_cluster_size]
    suppressed_cluster_count = len(cell_rows) - len(visible_rows)
    limited_visible_rows = visible_rows[: settings.HOTSPOT_MAX_CLUSTERS]

    # Resolve dominant category only for visible clusters (never querying suppressed cells)
    dominant_cat_by_cell: dict[str, str] = {}
    if limited_visible_rows:
        visible_keys = [row.cell_key for row in limited_visible_rows]
        cat_cell_rows = db.execute(
            select(
                cell_key.label("cell_key"),
                Category.name.label("category_name"),
                func.count(Complaint.id).label("cat_count"),
            )
            .join(Category, Complaint.category_id == Category.id)
            .where(*base_conds, cell_key.in_(visible_keys))
            .group_by(cell_key, Category.name)
            .order_by(cell_key.asc(), func.count(Complaint.id).desc(), Category.name.asc())
        ).all()
        for c_row in cat_cell_rows:
            if c_row.cell_key not in dominant_cat_by_cell:
                dominant_cat_by_cell[c_row.cell_key] = c_row.category_name

    clusters: list[HotspotClusterItem] = []
    for row in limited_visible_rows:
        digest = hashlib.sha256(f"{effective_grid_meters}:{row.cell_key}".encode()).hexdigest()[:12]
        clusters.append(
            HotspotClusterItem(
                cluster_id=f"hs-{digest}",
                centroid_latitude=_round_coord(float(row.centroid_lat)),
                centroid_longitude=_round_coord(float(row.centroid_lon)),
                grid_size_meters=effective_grid_meters,
                complaint_count=int(row.complaint_count),
                active_count=int(row.active_count or 0),
                resolved_count=int(row.resolved_count or 0),
                overdue_count=int(row.overdue_count or 0),
                dominant_category_name=dominant_cat_by_cell.get(row.cell_key),
            )
        )

    total_area_count = sum(int(row.complaint_count or 0) for row in cell_rows)
    if total_area_count < min_cluster_size:
        # Return an identical indistinguishable response for 0..min_cluster_size-1 matches
        # so comparing narrow filters or dates cannot infer whether sparse complaints exist.
        return HotspotAnalyticsResponse(
            filters=filters,
            status_scope=status_scope,  # type: ignore[arg-type]
            grid_size_meters=effective_grid_meters,
            min_cluster_size=min_cluster_size,
            bbox_applied=bbox is not None,
            suppressed_cluster_count=0,
            privacy_suppressed=True,
            suppressed_notice=(
                f"Area details are suppressed because fewer than {min_cluster_size} complaints "
                "(or none) match the selected geographic and category filters."
            ),
            clusters=[],
            summary=None,
            generated_at=now_utc,
        )

    # Area-level totals (safe only because total_area_count >= min_cluster_size)
    cat_dist_rows = db.execute(
        select(
            Category.id.label("category_id"),
            Category.name.label("category_name"),
            func.count(Complaint.id).label("complaint_count"),
        )
        .join(Category, Complaint.category_id == Category.id)
        .where(*base_conds)
        .group_by(Category.id, Category.name)
        .order_by(func.count(Complaint.id).desc())
    ).all()

    area_summary = HotspotAreaSummary(
        total_complaints=total_area_count,
        active_complaints=sum(int(row.active_count or 0) for row in cell_rows),
        resolved_complaints=sum(int(row.resolved_count or 0) for row in cell_rows),
        overdue_complaints=sum(int(row.overdue_count or 0) for row in cell_rows),
        category_distribution=[
            HotspotCategoryBreakdown(
                category_id=c_row.category_id,
                category_name=c_row.category_name,
                complaint_count=int(c_row.complaint_count or 0),
            )
            for c_row in cat_dist_rows
            if int(c_row.complaint_count or 0) >= min_cluster_size
        ],
    )

    suppressed_notice = (
        f"Clusters with fewer than {min_cluster_size} complaints are omitted to prevent individual location identification."
        if suppressed_cluster_count > 0
        else None
    )

    return HotspotAnalyticsResponse(
        filters=filters,
        status_scope=status_scope,  # type: ignore[arg-type]
        grid_size_meters=effective_grid_meters,
        min_cluster_size=min_cluster_size,
        bbox_applied=bbox is not None,
        suppressed_cluster_count=suppressed_cluster_count,
        privacy_suppressed=False,
        suppressed_notice=suppressed_notice,
        clusters=clusters,
        summary=area_summary,
        generated_at=now_utc,
    )
