# Social Media Misinformation Detection

CIS4930 Multimedia Expert Systems group project: Grace Toner, Hung Nguyen, Jason Guo, Savio Xavier, Hugh Tian.

An expert system that checks a social media post (image + caption) against expert-defined IF-THEN rules and labels it
**Likely Misleading**, **Needs Verification**, **Supported by Evidence**, or **Insufficient Information**, with an explanation.

## Setup (Windows, Python 3.12)

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000

## Project layout

| Path | What it is |
|---|---|
| `app.py` | Module 1: Flask routes + the pipeline that connects all modules |
| `misinfo/fact.py` | `Fact`, the object modules use to pass information |
| `misinfo/evidence.py` | Fact base (`EvidenceManager`) |
| `misinfo/post.py` | Module 2: Input Processing |
| `misinfo/analyzer.py` | Module 3: Multimedia Analyzer |
| `misinfo/knowledge_base.py` | Module 4: Knowledge Base |
| `misinfo/inference.py` | Module 5: Inference Engine |
| `misinfo/report.py` | Module 6: Results Generator |
| `rules/rules.json` | Expert rules |
| `templates/`, `static/` | Module 1 UI (HTML / CSS / JS) |
| `tests/` | Test posts and scripts |
| `docs/` | Architecture (`contracts.md`) and diagram |

See [docs/contracts.md](docs/contracts.md) for how the modules communicate.
