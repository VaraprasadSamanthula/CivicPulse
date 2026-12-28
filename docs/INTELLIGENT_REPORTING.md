# CivicPulse — Phase 8A Intelligent Complaint Reporting Architecture

## 1. Zero-Cost Architecture Overview

Phase 8A introduces three citizen-assistive reporting capabilities while retaining `₹0` infrastructure cost, zero new heavyweight Python or npm runtime packages, single-worker 512 MB Render compatibility, and complete English + Telugu accessibility:

1. **Advisory Multilingual Category Suggestion** (`POST /api/complaints/category-suggestions`)
2. **Optional Browser-Native Voice Input** (`VoiceDescriptionControls`)
3. **Enhanced PostGIS + TF-IDF Duplicate Detection** (`POST /api/complaints/duplicate-suggestions`)

---

## 2. Advisory Multilingual Category Classification (`backend/app/services/category_classifier.py`)

- **Database Grounding:** Active categories and routed default departments are queried live from `civicpulse.categories` and `civicpulse.departments` (`load_active_categories_for_classification`), preventing hardcoded UUIDs and supporting admin-created custom categories via DB `name`, `name_te`, and `description` indexing.
- **Unicode Tokenization (`text_similarity.py`):** Matches English/ASCII tokens (`>= 2` chars with lightweight suffix normalization) and Telugu Unicode syllable runs (`\u0C00-\u0C7F`), removing high-frequency English and Telugu stopwords.
- **Scoring & Uncertainty:** Curated category cue lexicons (`CATEGORY_LEXICONS`) combine title (`1.35x`) and description cues with repeated-term damping (`1.0..1.5x`). Confidence blends category dominance against competing candidates and signal strength; suggestions below `CONFIDENCE_UNCERTAIN_THRESHOLD = 0.45` (or inputs `< 8` characters) set `is_uncertain = True` and `top_category_id = None`.
- **Citizen Control:** The UI never auto-applies categories and never auto-submits complaints; citizens can explicitly click **Apply Suggestion**, **Ignore**, or select any category manually.
- **Sample Evaluation Baseline (`SAMPLE_EVALUATION_CASES`):** Evaluated on `24` clearly labeled **curated synthetic sample cases** (English, Telugu script, mixed language, and ambiguous inputs). Because this is a small synthetic development baseline rather than real municipal production traffic, production accuracy is **never** claimed or fabricated.
- **Future ML Upgrade Path:** `CategoryClassifierProtocol` cleanly separates scoring behind `suggest_complaint_categories()`, allowing a trained `scikit-learn` TF-IDF + linear model to replace `MultilingualKeywordCategoryClassifier` without schema or frontend contract changes once sufficient historical pilot data accumulates.

---

## 3. Optional Voice Reporting (`frontend/src/components/VoiceDescriptionControls.tsx`)

- Uses browser-native Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`) at zero server/API cost (`en-IN`, `en-US`, `te-IN`).
- Requests microphone permission **only** upon explicit click on **Start Voice Input**.
- Appends recognized final transcripts directly into the editable `Detailed Description` field so citizens always review and edit text before submission.
- **Privacy & Limitations:** Does **not** record, upload, or store raw audio files. Discloses in UI that speech recognition depends on the user's browser vendor implementation and network speech backend (e.g., Chromium vs browsers lacking `SpeechRecognition` support); manual typing remains the universal fallback, and physical Android/iOS microphone verification awaits HTTPS testing.

---

## 4. Intelligent Duplicate Ranking & Thresholds (`backend/app/services/complaints.py`)

Preserves all Phase 4 geospatial and privacy guards (`ST_DWithin` <= `50 m` default radius via GiST index, `90`-day lookback, `ACTIVE_COMMUNITY_STATUSES`, `is_community_visible = True`, no PII/raw address/private complaint exposure) while adding:

- **Multilingual TF-IDF Cosine Similarity:** Computed in pure Python across the draft text and spatial candidate corpus (`title + description + category_name`).
- **Cross-Category Near-Match Recall:** Fetches up to `20` active visible issues within `radius_meters`; same-category candidates remain eligible unconditionally, while cross-category candidates require `similarity_score >= 0.25`.
- **Weighted Combined Ranking (`match_score`, `0.0..1.0`):**
  - `0.45 * geo_score` (`1.0 - distance_m / radius_meters`)
  - `0.35 * tfidf_cosine_similarity`
  - `0.20 * category_score` (`1.0` same category, `0.4` same department, `0.0` otherwise)
- Ranked descending by `(match_score, similarity_score, -distance_meters)` up to `5` suggestions with human-readable distance, category/department, and shared-term explanations (`match_reasons`).
