# tests/

Test posts (images + captions + expected labels) and test scripts go here.

Run all tests from the repo root, inside the venv (stdlib `unittest`, no pytest):

```
.venv\Scripts\python -m unittest discover -s tests -v
```

| File | What it tests |
|---|---|
| `test_evidence.py` | `Fact` and the fact base (`EvidenceManager`): source priority and every derived fact |
| `test_pipeline.py` | The whole pipeline through the Flask app (`app.test_client()`), incl. the Florida-flood example |
| `fixtures/sample_rules.json` | 3 sample rules used by the tests (the real rules live in `rules/rules.json`) |
