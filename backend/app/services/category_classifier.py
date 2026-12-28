"""Zero-cost explainable multilingual category classification grounded in active DB categories."""

from dataclasses import dataclass
from typing import Protocol
import uuid

from sqlalchemy import asc, select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.department import Department
from app.services.text_similarity import tokenize_multilingual

# Curated bilingual keyword/phrase weights keyed by seeded category name (case-insensitive).
# Custom admin-added categories remain supported via live DB name/name_te/description matching.
CATEGORY_LEXICONS: dict[str, dict[str, float]] = {
    "potholes and road damage": {
        "pothole": 3.0,
        "potholes": 3.0,
        "road": 1.6,
        "asphalt": 2.2,
        "pavement": 2.2,
        "footpath": 2.0,
        "sidewalk": 2.0,
        "crack": 1.8,
        "cracks": 1.8,
        "pit": 1.8,
        "sunken": 2.4,
        "manhole": 2.0,
        "tar": 1.8,
        "damaged": 1.0,
        "broken": 1.0,
        "highway": 1.8,
        "speedbreaker": 2.2,
        "గుంత": 3.0,
        "గుంతలు": 3.0,
        "రోడ్డు": 2.0,
        "రహదారి": 2.2,
        "ఫుట్‌పాత్": 2.2,
        "దెబ్బతిన్న": 1.3,
        "పగిలిన": 1.4,
    },
    "garbage and waste management": {
        "garbage": 3.0,
        "trash": 2.8,
        "waste": 2.6,
        "rubbish": 2.6,
        "dump": 2.4,
        "dumping": 2.8,
        "dustbin": 2.8,
        "bin": 2.2,
        "bins": 2.2,
        "litter": 2.5,
        "sanitation": 2.2,
        "smell": 1.6,
        "stink": 1.8,
        "foul": 1.5,
        "uncollected": 2.6,
        "sweeping": 2.0,
        "debris": 1.8,
        "చెత్త": 3.0,
        "వ్యర్థాలు": 2.8,
        "డస్ట్‌బిన్": 2.8,
        "డంపింగ్": 2.6,
        "దుర్వాసన": 2.0,
        "శుభ్రత": 2.0,
    },
    "drainage and sewage": {
        "drain": 2.8,
        "drains": 2.8,
        "drainage": 3.0,
        "sewage": 3.0,
        "sewer": 3.0,
        "gutter": 2.8,
        "culvert": 2.6,
        "waterlogging": 2.8,
        "flooding": 2.4,
        "stagnant": 2.3,
        "overflow": 2.2,
        "overflowing": 2.4,
        "clogged": 2.4,
        "blocked": 2.0,
        "dirty": 1.3,
        "mosquito": 1.5,
        "mosquitoes": 1.5,
        "మురుగు": 3.0,
        "మురుగునీరు": 3.0,
        "మురుగునీటి": 3.0,
        "డ్రైనేజీ": 3.0,
        "డ్రెయిన్": 2.8,
        "కాలువ": 2.6,
        "నిలిచింది": 1.8,
        "పొంగుతోంది": 2.4,
    },
    "streetlight problems": {
        "streetlight": 3.2,
        "streetlights": 3.2,
        "light": 2.0,
        "lights": 2.0,
        "lamp": 2.6,
        "lamps": 2.6,
        "bulb": 2.6,
        "led": 2.2,
        "dark": 1.9,
        "darkness": 2.0,
        "flicker": 2.5,
        "flickering": 2.5,
        "electric": 1.8,
        "pole": 1.9,
        "wire": 1.7,
        "blackout": 2.2,
        "వీధి": 1.5,
        "దీపం": 3.0,
        "దీపాలు": 3.0,
        "లైట్": 2.6,
        "లైట్లు": 2.6,
        "చీకటి": 2.4,
        "స్తంభం": 2.0,
        "వెలగడం": 2.5,
    },
    "water supply issues": {
        "water": 2.2,
        "drinking": 2.4,
        "potable": 2.6,
        "tap": 2.6,
        "pipeline": 2.8,
        "pipe": 2.4,
        "leak": 2.2,
        "leaking": 2.4,
        "leakage": 2.5,
        "contaminated": 2.6,
        "shortage": 2.4,
        "supply": 2.0,
        "valve": 2.2,
        "borewell": 2.4,
        "tanker": 2.2,
        "నీరు": 2.4,
        "త్రాగునీరు": 3.0,
        "మంచినీరు": 3.0,
        "సరఫరా": 2.4,
        "పైప్": 2.6,
        "లీక్": 2.5,
        "కుళాయి": 2.6,
    },
    "public infrastructure damage": {
        "park": 2.4,
        "bench": 2.5,
        "benches": 2.5,
        "railing": 2.6,
        "railings": 2.6,
        "shelter": 2.5,
        "sign": 2.0,
        "signboard": 2.6,
        "signage": 2.6,
        "fence": 2.4,
        "wall": 1.8,
        "bridge": 2.2,
        "divider": 2.2,
        "playground": 2.6,
        "toilet": 2.4,
        "పార్కు": 2.6,
        "షెల్టర్": 2.6,
        "రెయిలింగ్": 2.6,
        "బోర్డు": 2.2,
        "మౌలిక": 2.4,
        "వసతి": 2.0,
    },
}

MIN_TEXT_LENGTH_FOR_CLASSIFICATION = 8
CONFIDENCE_UNCERTAIN_THRESHOLD = 0.45


@dataclass(frozen=True)
class ActiveCategoryInfo:
    """Lightweight representation of a DB-configured active civic category."""

    id: uuid.UUID
    name: str
    name_te: str | None
    description: str
    default_department_id: uuid.UUID | None
    default_department_name: str | None


@dataclass(frozen=True)
class CategorySuggestionCandidate:
    """Advisory classification output candidate for one active category."""

    category_id: uuid.UUID
    category_name: str
    category_name_te: str | None
    department_id: uuid.UUID | None
    department_name: str | None
    confidence: float
    confidence_band: str
    matched_signals: list[str]
    explanation: str
    explanation_te: str


@dataclass(frozen=True)
class CategoryClassificationResult:
    """Structured advisory classification outcome with uncertainty awareness."""

    suggestions: list[CategorySuggestionCandidate]
    top_category_id: uuid.UUID | None
    is_uncertain: bool
    status_message: str
    status_message_te: str
    model_version: str


class CategoryClassifierProtocol(Protocol):
    """Upgrade interface allowing future drop-in replacement by a trained ML model."""

    def suggest(
        self,
        *,
        title: str | None,
        description: str | None,
        categories: list[ActiveCategoryInfo],
    ) -> CategoryClassificationResult:
        ...


class MultilingualKeywordCategoryClassifier:
    """Zero-cost explainable multilingual classifier backed by DB categories + curated lexicons."""

    model_version = "lexicon-tfidf-v1"

    def suggest(
        self,
        *,
        title: str | None,
        description: str | None,
        categories: list[ActiveCategoryInfo],
    ) -> CategoryClassificationResult:
        combined = " ".join(part.strip() for part in (title, description) if part and part.strip())
        if len(combined) < MIN_TEXT_LENGTH_FOR_CLASSIFICATION:
            return CategoryClassificationResult(
                suggestions=[],
                top_category_id=None,
                is_uncertain=True,
                status_message="Enter a bit more detail in the title or description to generate a category suggestion.",
                status_message_te="వర్గ సూచన పొందడానికి శీర్షిక లేదా వివరణలో మరికొంత సమాచారం నమోదు చేయండి.",
                model_version=self.model_version,
            )

        title_tokens = tokenize_multilingual(title)
        desc_tokens = tokenize_multilingual(description)
        all_tokens = title_tokens + desc_tokens
        if not all_tokens:
            return CategoryClassificationResult(
                suggestions=[],
                top_category_id=None,
                is_uncertain=True,
                status_message="No recognizable civic keywords found. Please choose a category manually.",
                status_message_te="స్పష్టమైన కీవర్డ్‌లు కనుగొనబడలేదు. దయచేసి మీరే వర్గాన్ని ఎంచుకోండి.",
                model_version=self.model_version,
            )

        title_set = set(title_tokens)
        token_set = set(all_tokens)

        scored: list[tuple[float, list[str], ActiveCategoryInfo]] = []
        for cat in categories:
            key = cat.name.strip().lower()
            if key == "others":
                continue

            lexicon: dict[str, float] = dict(CATEGORY_LEXICONS.get(key, {}))
            # Index DB category name, Telugu name, and description dynamically so custom categories work.
            for db_tok in tokenize_multilingual(f"{cat.name} {cat.name_te or ''}"):
                lexicon.setdefault(db_tok, 2.0)
            for desc_tok in tokenize_multilingual(cat.description):
                lexicon.setdefault(desc_tok, 1.0)

            raw_score = 0.0
            matched: list[str] = []
            for term in sorted(token_set):
                weight = lexicon.get(term)
                if weight is None:
                    continue
                # Title hits get slightly higher emphasis than description-only hits.
                multiplier = 1.35 if term in title_set else 1.0
                # Also reward repeated mention modestly without dominating.
                freq_boost = 1.0 + min(0.5, (all_tokens.count(term) - 1) * 0.25)
                raw_score += weight * multiplier * freq_boost
                matched.append(term)

            if raw_score > 0.0:
                scored.append((raw_score, matched[:6], cat))

        if not scored:
            return CategoryClassificationResult(
                suggestions=[],
                top_category_id=None,
                is_uncertain=True,
                status_message="Uncertain match — please select the most accurate category manually (or choose Others).",
                status_message_te="సరైన వర్గం ఖచ్చితంగా నిర్ధారించబడలేదు — దయచేసి మీరే వర్గాన్ని (లేదా 'ఇతర పౌర సమస్యలు') ఎంచుకోండి.",
                model_version=self.model_version,
            )

        scored.sort(key=lambda item: (-item[0], item[2].name))
        total_mass = sum(s[0] for s in scored)
        top_raw = scored[0][0]
        second_raw = scored[1][0] if len(scored) > 1 else 0.0

        # Smooth confidence combining strength of top evidence against minimum strong signal (~4.0)
        # and margin over competing categories so ambiguous inputs stay honest (`is_uncertain=True`).
        strength_factor = min(1.0, top_raw / 4.2)
        dominance_factor = top_raw / max(top_raw + second_raw, 1e-6)
        top_confidence = round(min(0.96, max(0.15, (0.65 * dominance_factor + 0.35 * strength_factor) * min(1.0, 0.55 + top_raw / 6.0))), 2)

        suggestions: list[CategorySuggestionCandidate] = []
        for idx, (raw_val, matched, cat) in enumerate(scored[:3]):
            if idx == 0:
                conf = top_confidence
            else:
                share = raw_val / max(total_mass, 1e-6)
                conf = round(min(top_confidence - 0.05, max(0.1, share * strength_factor)), 2)

            band = "high" if conf >= 0.72 else "medium" if conf >= CONFIDENCE_UNCERTAIN_THRESHOLD else "low"
            kw_preview = ", ".join(matched[:4])
            dept_label = cat.default_department_name or "General Civic Operations"
            suggestions.append(
                CategorySuggestionCandidate(
                    category_id=cat.id,
                    category_name=cat.name,
                    category_name_te=cat.name_te,
                    department_id=cat.default_department_id,
                    department_name=cat.default_department_name,
                    confidence=conf,
                    confidence_band=band,
                    matched_signals=matched,
                    explanation=f"Matched cues ({kw_preview}) pointing to {cat.name} ({dept_label}).",
                    explanation_te=f"గుర్తించిన అంశాలు ({kw_preview}) ఆధారంగా '{cat.name_te or cat.name}' వర్గం సూచించబడింది.",
                )
            )

        is_uncertain = top_confidence < CONFIDENCE_UNCERTAIN_THRESHOLD
        top_id = None if is_uncertain else suggestions[0].category_id
        if is_uncertain:
            msg_en = "Low-confidence suggestion — please review carefully or pick a category manually."
            msg_te = "తక్కువ నమ్మకంతో సూచన ఇవ్వబడింది — దయచేసి పరిశీలించి సరైన వర్గాన్ని మీరే ఎంచుకోండి."
        else:
            msg_en = f"Suggested category: {suggestions[0].category_name} (advisory only — please confirm)."
            msg_te = f"సూచించబడిన వర్గం: {suggestions[0].category_name_te or suggestions[0].category_name} (సలహా మాత్రమే — దయచేసి నిర్ధారించండి)."

        return CategoryClassificationResult(
            suggestions=suggestions,
            top_category_id=top_id,
            is_uncertain=is_uncertain,
            status_message=msg_en,
            status_message_te=msg_te,
            model_version=self.model_version,
        )


_default_classifier = MultilingualKeywordCategoryClassifier()


def load_active_categories_for_classification(db: Session) -> list[ActiveCategoryInfo]:
    """Load active DB categories and default departments as classification source of truth."""
    stmt = (
        select(Category, Department.name)
        .outerjoin(Department, Category.default_department_id == Department.id)
        .where(Category.is_active.is_(True))
        .order_by(asc(Category.name))
    )
    rows = db.execute(stmt).all()
    return [
        ActiveCategoryInfo(
            id=cat.id,
            name=cat.name,
            name_te=cat.name_te,
            description=cat.description,
            default_department_id=cat.default_department_id,
            default_department_name=dept_name,
        )
        for cat, dept_name in rows
    ]


def suggest_complaint_categories(
    db: Session,
    *,
    title: str | None,
    description: str | None,
    classifier: CategoryClassifierProtocol = _default_classifier,
) -> CategoryClassificationResult:
    """Suggest civic issue categories from live DB categories without mutating anything."""
    categories = load_active_categories_for_classification(db)
    return classifier.suggest(title=title, description=description, categories=categories)


# Curated synthetic baseline evaluation dataset (clearly marked sample data — NOT real user records).
SAMPLE_EVALUATION_CASES: tuple[tuple[str, str, str], ...] = (
    ("Deep pothole on main road", "Large pothole near bus stop slowing vehicles.", "Potholes and Road Damage"),
    ("Broken pedestrian pavement", "Sunken asphalt near junction manhole causing bike falls.", "Potholes and Road Damage"),
    ("రోడ్డుపై పెద్ద గుంత", "బస్ స్టాప్ దగ్గర రహదారి దెబ్బతిన్నది.", "Potholes and Road Damage"),
    ("గుంతలు పూడ్చాలి", "ఫుట్‌పాత్ మరియు రోడ్డు పగిలిన చోట గుంతలు ఉన్నాయి.", "Potholes and Road Damage"),
    ("Overflowing garbage bin", "Uncollected trash creating foul smell near school gate.", "Garbage and Waste Management"),
    ("Illegal waste dumping", "Plastic waste and garbage pile on corner lot.", "Garbage and Waste Management"),
    ("చెత్త సేకరణ లేదు", "వీధి మూలలో చెత్త డస్ట్‌బిన్ నిండి దుర్వాసన వస్తోంది.", "Garbage and Waste Management"),
    ("వ్యర్థాల డంపింగ్", "చెత్త మరియు వ్యర్థాలు రోడ్డుపై వేస్తున్నారు.", "Garbage and Waste Management"),
    ("Blocked storm drain", "Sewage overflow and stagnant dirty waterlogging in lane.", "Drainage and Sewage"),
    ("Clogged gutter overflowing", "Sewer line blocked causing mosquito breeding.", "Drainage and Sewage"),
    ("మురుగునీరు పొంగుతోంది", "డ్రైనేజీ కాలువ మూసుకుపోయి రోడ్డుపై నీరు నిలిచింది.", "Drainage and Sewage"),
    ("డ్రెయిన్ సమస్య", "మురుగునీటి కాలువ శుభ్రం చేయాలి.", "Drainage and Sewage"),
    ("Streetlight not working", "Dark lane for four nights due to broken LED lamp.", "Streetlight Problems"),
    ("Flickering lamp post", "Electric pole bulb keeps flickering near crossing.", "Streetlight Problems"),
    ("వీధి దీపం వెలగడం లేదు", "మా వీధిలో లైట్లు లేక రాత్రి చీకటిగా ఉంది.", "Streetlight Problems"),
    ("దీపాలు రిపేర్", "వీధి లైట్ స్తంభం బల్బ్ పాడైంది.", "Streetlight Problems"),
    ("Leaking drinking water pipe", "Main water pipeline valve leaking clean water daily.", "Water Supply Issues"),
    ("No potable water supply", "Tap water supply stopped and contaminated in morning.", "Water Supply Issues"),
    ("త్రాగునీటి పైప్ లీక్", "మంచినీటి కుళాయి పైప్ పగిలి నీరు వృథా అవుతోంది.", "Water Supply Issues"),
    ("నీటి సరఫరా లేదు", "త్రాగునీరు మూడు రోజులుగా రావడం లేదు.", "Water Supply Issues"),
    ("Damaged park bench railing", "Public playground fence and bus shelter railing broken.", "Public Infrastructure Damage"),
    ("Broken bus shelter signboard", "Municipal park benches and signage damaged badly.", "Public Infrastructure Damage"),
    ("పార్కు రెయిలింగ్ దెబ్బతిన్నది", "ప్రజా పార్కులో బెంచీలు మరియు బోర్డు విరిగిపోయాయి.", "Public Infrastructure Damage"),
    ("Need help near market", "Something looks strange since yesterday evening here.", "UNCERTAIN"),
)


def evaluate_baseline_dataset(
    categories: list[ActiveCategoryInfo],
    classifier: CategoryClassifierProtocol = _default_classifier,
) -> dict[str, object]:
    """Run deterministic offline evaluation over the curated synthetic sample cases."""
    correct = 0
    results: list[dict[str, object]] = []
    for title, desc, expected in SAMPLE_EVALUATION_CASES:
        out = classifier.suggest(title=title, description=desc, categories=categories)
        predicted = (
            "UNCERTAIN"
            if out.is_uncertain or not out.suggestions
            else out.suggestions[0].category_name
        )
        matched = predicted == expected
        if matched:
            correct += 1
        results.append(
            {
                "title": title,
                "expected": expected,
                "predicted": predicted,
                "matched": matched,
                "confidence": out.suggestions[0].confidence if out.suggestions else 0.0,
            }
        )
    total = len(SAMPLE_EVALUATION_CASES)
    return {
        "dataset_type": "curated_synthetic_sample",
        "total_cases": total,
        "matched_cases": correct,
        "sample_accuracy": round(correct / max(total, 1), 3),
        "cases": results,
    }
