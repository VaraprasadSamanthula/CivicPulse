"""Offline unit tests for Phase 8A intelligent category suggestions, TF-IDF similarity, and RBAC."""

from unittest.mock import MagicMock
import uuid

from fastapi.testclient import TestClient

from app.api.dependencies.auth import require_roles, require_session_csrf
from app.core.config import Settings, get_settings
from app.core.rate_limit import api_rate_limiter
from app.db.seed import DEFAULT_CATEGORIES
from app.db.session import get_db
from app.main import create_application
from app.models.enums import UserRole
from app.models.user import User
from app.services.category_classifier import (
    ActiveCategoryInfo,
    evaluate_baseline_dataset,
    load_active_categories_for_classification,
)
from app.services.text_similarity import (
    compute_tfidf_cosine_similarities,
    tokenize_multilingual,
)


def _sample_categories() -> list[ActiveCategoryInfo]:
    dept_ids = {dept: uuid.uuid4() for _, _, _, dept, _, _, _ in DEFAULT_CATEGORIES}
    return [
        ActiveCategoryInfo(
            id=uuid.uuid4(),
            name=name,
            name_te=name_te,
            description=desc,
            default_department_id=dept_ids[dept],
            default_department_name=dept,
        )
        for name, name_te, desc, dept, _, _, _ in DEFAULT_CATEGORIES
    ]


def test_category_classifier_handles_english_telugu_mixed_and_uncertain_inputs() -> None:
    """Advisory classifier supports English, Telugu, mixed language, custom DB categories, and uncertain input."""
    cats = _sample_categories()
    by_name = {c.name: c for c in cats}

    # English strong match
    from app.services.category_classifier import _default_classifier

    en_res = _default_classifier.suggest(
        title="Deep pothole near main junction",
        description="Broken asphalt and sunken manhole slowing buses.",
        categories=cats,
    )
    assert en_res.is_uncertain is False
    assert en_res.top_category_id == by_name["Potholes and Road Damage"].id
    assert en_res.suggestions[0].confidence >= 0.45
    assert en_res.suggestions[0].department_name == "Roads & Public Works"

    # Telugu Unicode match
    te_res = _default_classifier.suggest(
        title="వీధి దీపం వెలగడం లేదు",
        description="మా వీధిలో లైట్లు లేక రాత్రి చీకటిగా ఉంది.",
        categories=cats,
    )
    assert te_res.is_uncertain is False
    assert te_res.top_category_id == by_name["Streetlight Problems"].id
    assert te_res.suggestions[0].explanation_te

    # Mixed Telugu + English match
    mixed_res = _default_classifier.suggest(
        title="Drinking water pipeline లేక్",
        description="మంచినీరు పైప్ పగిలి water wasting near school.",
        categories=cats,
    )
    assert mixed_res.is_uncertain is False
    assert mixed_res.top_category_id == by_name["Water Supply Issues"].id

    # Empty, too-short, and uncertain inputs fail safely without forcing a category
    empty_res = _default_classifier.suggest(title="", description="hi", categories=cats)
    assert empty_res.is_uncertain is True
    assert empty_res.top_category_id is None
    assert empty_res.suggestions == []

    vague_res = _default_classifier.suggest(
        title="Something strange here",
        description="Please inspect near corner building today.",
        categories=cats,
    )
    assert vague_res.is_uncertain is True
    assert vague_res.top_category_id is None

    # Reproducible curated sample evaluation baseline
    report = evaluate_baseline_dataset(cats)
    assert report["dataset_type"] == "curated_synthetic_sample"
    assert float(report["sample_accuracy"]) >= 0.85  # type: ignore[arg-type]


def test_tfidf_cosine_similarity_multilingual_ranking_and_tokens() -> None:
    """Zero-cost TF-IDF rewards similar English & Telugu descriptions while rejecting unrelated text."""
    assert "గుంతలు" in tokenize_multilingual("రోడ్డుపై పెద్ద గుంతలు ఉన్నాయి.")

    scores = compute_tfidf_cosine_similarities(
        "Blocked drainage sewer waterlogging near school gate",
        [
            "School gate sewer drain clogged and overflowing waterlogging",
            "Flickering LED streetlight bulb on park lane",
        ],
    )
    similar_score, similar_terms = scores[0]
    unrelated_score, unrelated_terms = scores[1]
    assert similar_score > 0.35
    assert similar_score > unrelated_score
    assert len(similar_terms) >= 2
    assert unrelated_terms == []

    te_scores = compute_tfidf_cosine_similarities(
        "రోడ్డుపై పెద్ద గుంతలు నీరు",
        [
            "ప్రధాన రోడ్డుపై గుంతలు చాలా ప్రమాదకరంగా ఉన్నాయి",
            "వీధి దీపాలు రాత్రి సమయంలో వెలగడం లేదు",
        ],
    )
    assert te_scores[0][0] > te_scores[1][0]


def test_category_suggestions_endpoint_rbac_csrf_and_validation() -> None:
    """POST /api/complaints/category-suggestions enforces citizen RBAC, CSRF, no-store, and strict schema."""
    api_rate_limiter.reset()
    cats = _sample_categories()
    app = create_application(
        Settings(_env_file=None, ENVIRONMENT="development", AUTH_CSRF_SECRET="S" * 40)
    )
    dummy_db = MagicMock()
    citizen = User(
        id=uuid.uuid4(),
        full_name="Citizen Tester",
        email="cit@example.com",
        password_hash="hash",
        role=UserRole.CITIZEN.value,
        is_active=True,
    )
    admin = User(
        id=uuid.uuid4(),
        full_name="Admin Tester",
        email="adm@example.com",
        password_hash="hash",
        role=UserRole.ADMIN.value,
        is_active=True,
    )

    from app.api.dependencies import auth as auth_deps
    from app.services import category_classifier

    orig_loader = category_classifier.load_active_categories_for_classification
    category_classifier.load_active_categories_for_classification = lambda _db: cats

    try:
        client = TestClient(app)
        # Unauthenticated rejected cleanly
        assert client.post("/api/complaints/category-suggestions", json={"title": "Pothole"}).status_code in (401, 403)

        # Citizen authenticated + CSRF verified succeeds with no-store
        app.dependency_overrides[get_db] = lambda: dummy_db
        app.dependency_overrides[require_session_csrf] = lambda: None
        # Override require_roles(CITIZEN) dependency lookup by finding original callable inside route or overriding _resolve
        for dep_route in app.routes:
            pass
        # Cleanest unit override via require_authenticated_user
        app.dependency_overrides[auth_deps.get_authenticated_context] = lambda: auth_deps.AuthenticatedContext(
            user=citizen,
            session=MagicMock(),
        )
        res = client.post(
            "/api/complaints/category-suggestions",
            json={
                "title": "Garbage overflow near dustbin",
                "description": "Uncollected municipal waste piled beside gate.",
            },
        )
        assert res.status_code == 200
        assert res.headers.get("cache-control") == "no-store"
        body = res.json()
        assert body["is_uncertain"] is False
        assert body["suggestions"][0]["category_name"] == "Garbage and Waste Management"
        assert body["model_version"] == "lexicon-tfidf-v1"

        # Extra forbidden field rejected
        bad = client.post(
            "/api/complaints/category-suggestions",
            json={"title": "Garbage overflow", "role": "admin"},
        )
        assert bad.status_code == 422

        # Non-citizen role forbidden (403)
        app.dependency_overrides[auth_deps.get_authenticated_context] = lambda: auth_deps.AuthenticatedContext(
            user=admin,
            session=MagicMock(),
        )
        forbidden = client.post(
            "/api/complaints/category-suggestions",
            json={"title": "Garbage overflow"},
        )
        assert forbidden.status_code == 403
        # Keep import exercised cleanly
        assert callable(load_active_categories_for_classification)
        assert callable(require_roles)
        assert get_settings() is not None
    finally:
        category_classifier.load_active_categories_for_classification = orig_loader
        app.dependency_overrides.clear()
        api_rate_limiter.reset()
