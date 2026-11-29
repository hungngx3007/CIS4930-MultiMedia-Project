# System Architecture: Social Media Misinformation Detection

**Owner:** Hung (System Architecture) · **Status:** Draft v0.2 (2026-11-22)

**Scope of this page:** the tech stack, the six program modules, and how the modules communicate. These are the parts teammates build against.
**Not covered here (owned by teammates):** the rules and their wording/weights (Grace), the inputs, outputs and four labels (Jason), class and method details (Savio), schedule, integration and testing (Hugh).

---

## 1. Tech stack

| Layer | Choice | Used in |
|---|---|---|
| Backend and all analysis logic | Python 3.12 | Modules 2–6 |
| Web framework | Flask | Module 1 (connects the UI to the Python backend) |
| UI | HTML / CSS / JavaScript | Module 1 |
| Image handling | Pillow (opening images, reading EXIF metadata) | Modules 2, 3 |
| Rule storage | JSON | Module 4 |

### Change since Milestone 2
**CLIP and EasyOCR are dropped.** Both need PyTorch (~2 GB), which is slow to install and run on our laptops. Module 3 now gets image information from **EXIF metadata** (date taken, GPS, editing software) and from **verification evidence the user enters**, such as the original date or location of the image. Milestone 2 already allowed manual evidence for the prototype ("some verification evidence may be entered manually").

## 2. The six modules

| # | Module | Responsibility | Receives | Produces | File |
|---|---|---|---|---|---|
| 1 | User Interface | Upload form and results page. Displays only, no analysis. | User input | HTTP request → Module 2; shows Module 6's report | `app.py`, `templates/`, `static/` |
| 2 | Input Processing | Checks the input (file type, size, missing fields) and separates the image from the caption | Form data + image file | A validated post object | `misinfo/post.py` |
| 3 | Multimedia Analyzer | Turns the caption, image metadata and user evidence into Facts | Validated post | `list[Fact]` → fact base | `misinfo/analyzer.py` |
| 4 | Knowledge Base | Loads the expert rules from JSON and serves them | `rules/rules.json` | `list[rule]` | `misinfo/knowledge_base.py` |
| 5 | Inference Engine | Matches Facts against rules, records which rules fire, computes the risk score | Facts + rules | Triggered rules + risk score | `misinfo/inference.py` |
| 6 | Results Generator | Picks the label and writes the plain-language explanation | Triggered rules + score + facts | Report (JSON) → Module 1 | `misinfo/report.py` |

Shared component: the **fact base** (`EvidenceManager`, `misinfo/evidence.py`) holds all Facts for the current post.

## 3. How modules communicate

### 3.1 Data flow

```
[1 UI] --form + image--> [2 Input Processing] --validated post--> [3 Multimedia Analyzer]
                                                                          |
                                                                     writes Facts
                                                                          v
[4 Knowledge Base] --rules--> [5 Inference Engine] <--reads Facts-- [Fact base]
                                       |
                          triggered rules + risk score
                                       v
                             [6 Results Generator] --report JSON--> [1 UI]
```

Each request runs once, top to bottom. Nothing is stored between requests.

### 3.2 The `Fact` object

All information passed between Modules 3, 5 and 6 is a `Fact`:

```python
@dataclass
class Fact:
    name: str                 # a name from §3.3
    value: Any                # str | int | float | bool
    source: str               # "caption" | "exif" | "manual" | "derived"
    confidence: float = 1.0   # 0.0 – 1.0
    note: str = ""            # optional, used in explanations
```

Conventions:
- **Dates** are `"YYYY-MM-DD"`. **Locations** are lowercase text.
- **Unknown information is left out**, never stored as an empty Fact.
- If two Facts have the same name, the fact base keeps the more reliable one: **manual > exif > caption**.
- **Derived** Facts are comparisons the fact base computes after Module 3 finishes, e.g. "the claimed date and the original date disagree".

### 3.3 Fact names (shared vocabulary)

Rules can only reference facts that exist, so these names are the contract between Module 3 (writes) and Modules 4–5 (read). The list comes from what the 10 Milestone 2 rules need. To add a name, tell Hung and Grace.

| Fact name | Comes from | `source` |
|---|---|---|
| `caption_text`, `claimed_date`, `claimed_location`, `has_factual_claim`, `satire_disclosed` | Caption | caption |
| `exif_date`, `exif_gps`, `exif_software` | Image metadata | exif |
| `original_image_date`, `original_image_location`, `supporting_source_count`, `factcheck_verdict`, `source_is_satire`, `manipulation_suspected`, `headline_contradicts_article`, `image_prior_event` | User-entered evidence | manual |
| `date_mismatch`, `location_mismatch`, `has_supporting_sources`, `evidence_count` | Fact base comparisons | derived |

### 3.4 Pipeline (what `app.py` runs)

```python
post = SocialMediaPost(form, image)            # Module 2
facts = EvidenceManager()                      # fact base
for f in MultimediaAnalyzer(post).generate_facts():
    facts.add_fact(f)                          # Module 3 writes
facts.check_consistency()                      # adds derived facts
engine = InferenceEngine(KnowledgeBase(), facts)   # Modules 4 + 5
triggered = engine.evaluate_rules()
score = engine.calculate_risk_score()
report = ReportGenerator(triggered, score, facts.get_facts()).generate_report()  # Module 6
```

Class and method names follow the Milestone 2 class diagram. Savio owns the details.

## 4. Folder layout

```
app.py                  # Module 1: Flask routes + pipeline
misinfo/
    fact.py             # Fact
    post.py             # Module 2
    analyzer.py         # Module 3
    evidence.py         # fact base
    knowledge_base.py   # Module 4
    inference.py        # Module 5
    report.py           # Module 6
rules/rules.json        # Module 4 data
templates/  static/     # Module 1
tests/
docs/
```

## 5. What this needs from teammates

- **Grace:** rules in `rules/rules.json` that refer to facts by the names in §3.3. The exact JSON layout needs to be agreed between Grace and whoever builds Module 5.
- **Jason:** the final list of input fields (which drives Module 3's manual Facts) and the four output labels.
- **Savio:** class and method details consistent with the module boundaries in §2.
- **Hugh:** integration testing along the flow in §3.1.
