# EvidenceLens

EvidenceLens is an MSc research prototype that checks factual claims against English Wikipedia. It shows the sentences behind each result, their relevance scores and links to the original articles so readers can judge the evidence themselves.

For example, given **“The NHS was founded in 1948”**, the app searches for relevant articles and compares the dates and wording in the retrieved sentences with the claim.

## How it works

1. The claim analyser screens out questions, subjective statements and very short inputs.
2. The retriever queries the Wikipedia API and splits article extracts into sentences.
3. The scoring module ranks sentences using cosine similarity over word counts. It checks overlapping terms, conflicting numbers, negation and simple relationships.
4. The Streamlit app displays **Supported**, **Contradicted** or **Insufficient evidence** alongside the highest-ranked sentences. Inputs that fail the first step receive **Not checkable**.

The rules can miss context. A conflicting date can refer to a different event, and a failed search can leave the app without usable evidence. Review the linked sources before drawing conclusions.

## Evaluation results

EvidenceLens matched the reference label for **60 of 100 claims** in the technical evaluation. It recognised supported claims most often and struggled most when the evidence was insufficient.

| Reference label | Correct / tested | Recall |
| --- | ---: | ---: |
| Supported | 26 / 34 | 76.5% |
| Contradicted | 19 / 33 | 57.6% |
| Insufficient evidence | 15 / 33 | 45.5% |

The most common error was giving a *Supported* verdict for claims with insufficient evidence. This happened in 14 of the 33 such cases. A next step is to test whether stricter checks on dates and relationships reduce these false positives.

In a separate user study, **10 participants** submitted **81 task responses**. Asked “Was the evidence useful?”, they answered **Yes** 46 times, **Partly** 18 times and **No** 17 times. These responses measure perceived usefulness across repeated tasks, separately from the accuracy test.

## Run locally on macOS or Linux

From the project folder, run these commands with Python 3 installed.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The app opens with the original study consent and background screens. This repository is for local review. No live study is being conducted here. To explore the code without filling out the study forms, try the offline example below.

```bash
python - <<'PY'
from src.outcome_generator import generate_basic_outcome

claim = "The NHS was founded in 1948."
source = {
    "title": "Example text",
    "url": "https://example.org/",
    "sentences": ["The NHS was founded in 1948 in the United Kingdom."],
}
print(generate_basic_outcome(claim, [source])["outcome"])
PY
```

## Evaluation and privacy

The app creates a local SQLite database on first use. Live searches send claim text to Wikipedia. Use fictional test inputs and keep the database and exports private. The researcher view is disabled unless the environment variable `EVIDENCELENS_RESEARCHER_PASSWORD` is set before launch. This prototype is designed for local use.

The two analysis scripts are optional. They depend on evaluation inputs excluded from this repository.

- `technical_evaluation.py` compares saved predictions for `TECH_EVAL` with reference labels in `technical_data_with_outputs/technical_evaluation_claims.csv`.
- `user_evaluation_analysis.py` summarises background responses, claim results and task feedback from a populated study database.

Both scripts produce Excel workbooks. The original participant records, evaluation files and exported results are excluded.
