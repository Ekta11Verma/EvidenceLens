import sqlite3
from pathlib import Path

import pandas as pd
#from openpyxl.styles import Alignment, Border, Font, PatternFill, Side


DATABASE_PATH = Path("evidencelens_evaluation.db")
OUTPUT_DIR = Path("user_evaluation_outputs")


def normalise_label(label):
    label = str(label).strip().lower()

    label_map = {
        "supports": "supported",
        "supported": "supported",
        "refutes": "contradicted",
        "contradicted": "contradicted",
        "not enough info": "insufficient evidence",
        "not_enough_info": "insufficient evidence",
        "nei": "insufficient evidence",
        "insufficient evidence": "insufficient evidence",
        "unknown": "unknown",
        "nan": "unknown",
        "none": "unknown",
    }

    return label_map.get(label, label)


def yes_partly_no_score(value):
    mapping = {
        "No": 1,
        "Partly": 2,
        "Yes": 3,
    }
    return mapping.get(value, None)


def safe_columns(dataframe, wanted_columns):
    return [column for column in wanted_columns if column in dataframe.columns]


OUTPUT_DIR.mkdir(exist_ok=True)

with sqlite3.connect(DATABASE_PATH) as connection:
    background = pd.read_sql_query(
        "SELECT * FROM participant_background",
        connection,
    )

    task_feedback = pd.read_sql_query(
        "SELECT * FROM task_feedback",
        connection,
    )

    claim_results = pd.read_sql_query(
        "SELECT * FROM claim_results",
        connection,
    )


# Keep real study participants only: P01, P02, P03...
# This excludes TECH_EVAL from user evaluation analysis.
background = background[
    background["participant_id"].str.match(r"^P\d+$", na=False)
].copy()

task_feedback = task_feedback[
    task_feedback["participant_id"].str.match(r"^P\d+$", na=False)
].copy()

claim_results = claim_results[
    claim_results["participant_id"].str.match(r"^P\d+$", na=False)
].copy()


# Mark claim type
task_feedback["claim_group"] = task_feedback["claim_id"].apply(
    lambda value: "Self-entered claim"
    if str(value).startswith("SELF")
    else "Prepared claim"
)

task_feedback["is_prepared_claim"] = task_feedback["claim_id"].str.startswith(
    "C",
    na=False,
)

task_feedback["is_self_claim"] = task_feedback["claim_id"].str.startswith(
    "SELF",
    na=False,
)


# Normalise labels before comparing
task_feedback["expected_normalised"] = task_feedback["expected_category"].apply(
    normalise_label
)

task_feedback["system_normalised"] = task_feedback["system_outcome"].apply(
    normalise_label
)


# Only prepared claims have expected labels.
# Self-entered claims should not be marked correct or incorrect.
task_feedback["is_system_correct"] = None

prepared_mask = task_feedback["is_prepared_claim"]

task_feedback.loc[prepared_mask, "is_system_correct"] = (
    task_feedback.loc[prepared_mask, "expected_normalised"]
    == task_feedback.loc[prepared_mask, "system_normalised"]
)


# Convert Yes / Partly / No into numeric score
task_feedback["evidence_useful_score"] = task_feedback["evidence_useful"].apply(
    yes_partly_no_score
)


# Join participant background to every task feedback row
joined = task_feedback.merge(
    background,
    on="participant_id",
    how="left",
    suffixes=("_task", "_background"),
)


# Join claim result metadata
claim_result_columns = safe_columns(
    claim_results,
    [
        "participant_id",
        "claim_id",
        "claim_type",
        "explanation",
        "explaination",
        "evidence_json",
        "confidence",
    ],
)

claim_results_small = claim_results[claim_result_columns].copy()

joined = joined.merge(
    claim_results_small,
    on=["participant_id", "claim_id"],
    how="left",
)


# 1. Participant-level summary
participant_summary = joined.groupby("participant_id").agg(
    age=("age", "first"),
    tech_background=("tech_background", "first"),
    source_checking_frequency=("source_checking_frequency", "first"),
    online_reliability_confidence=("online_reliability_confidence", "first"),
    used_fact_checking_tool=("used_fact_checking_tool", "first"),
    used_ai_tool=("used_ai_tool", "first"),
    total_feedback_rows=("claim_id", "count"),
    prepared_claim_feedback_rows=("is_prepared_claim", "sum"),
    self_claim_feedback_rows=("is_self_claim", "sum"),
    avg_evidence_useful_score=("evidence_useful_score", "mean"),
    avg_outcome_clear=("outcome_clear", "mean"),
    avg_source_links_helpful=("source_links_helpful", "mean"),
    avg_trust_system=("trust_system", "mean"),
).reset_index()


# Prepared-claim accuracy per participant
prepared_rows = joined[joined["is_prepared_claim"]].copy()

prepared_accuracy = prepared_rows.groupby("participant_id").agg(
    prepared_claims_answered=("claim_id", "count"),
    prepared_correct=("is_system_correct", "sum"),
).reset_index()

prepared_accuracy["prepared_accuracy"] = (
    prepared_accuracy["prepared_correct"]
    / prepared_accuracy["prepared_claims_answered"]
)

participant_summary = participant_summary.merge(
    prepared_accuracy,
    on="participant_id",
    how="left",
)


# 2. Claim-level summary for prepared claims
prepared_claim_summary = prepared_rows.groupby(
    ["claim_id", "expected_category", "system_outcome"]
).agg(
    feedback_count=("participant_id", "count"),
    correct_count=("is_system_correct", "sum"),
    avg_evidence_useful_score=("evidence_useful_score", "mean"),
    avg_outcome_clear=("outcome_clear", "mean"),
    avg_source_links_helpful=("source_links_helpful", "mean"),
    avg_trust_system=("trust_system", "mean"),
).reset_index()

prepared_claim_summary["accuracy"] = (
    prepared_claim_summary["correct_count"]
    / prepared_claim_summary["feedback_count"]
)


# 3. Self-claim feedback summary
self_rows = joined[joined["is_self_claim"]].copy()

self_claim_summary = self_rows.groupby("participant_id").agg(
    self_claim_feedback_rows=("claim_id", "count"),
    avg_self_evidence_useful_score=("evidence_useful_score", "mean"),
    avg_self_outcome_clear=("outcome_clear", "mean"),
    avg_self_source_links_helpful=("source_links_helpful", "mean"),
    avg_self_trust_system=("trust_system", "mean"),
).reset_index()


# 4. Background relationship summary
background_group_summary = joined.groupby(
    ["tech_background", "used_fact_checking_tool", "used_ai_tool"]
).agg(
    participants=("participant_id", "nunique"),
    feedback_rows=("claim_id", "count"),
    avg_evidence_useful_score=("evidence_useful_score", "mean"),
    avg_outcome_clear=("outcome_clear", "mean"),
    avg_source_links_helpful=("source_links_helpful", "mean"),
    avg_trust_system=("trust_system", "mean"),
).reset_index()


# 5. Evidence usefulness relationship summary
evidence_usefulness_summary = joined.groupby("evidence_useful").agg(
    feedback_rows=("claim_id", "count"),
    avg_outcome_clear=("outcome_clear", "mean"),
    avg_source_links_helpful=("source_links_helpful", "mean"),
    avg_trust_system=("trust_system", "mean"),
).reset_index()


# 6. Numeric correlations
numeric_columns = [
    "age",
    "online_reliability_confidence",
    "evidence_useful_score",
    "outcome_clear",
    "source_links_helpful",
    "trust_system",
]

available_numeric_columns = safe_columns(joined, numeric_columns)

numeric_data = joined[available_numeric_columns].apply(
    pd.to_numeric,
    errors="coerce",
)

correlations = numeric_data.corr()


# 7. Participant comments for qualitative analysis
comment_columns = safe_columns(
    joined,
    [
        "participant_id",
        "claim_id",
        "claim_group",
        "claim_text",
        "expected_category",
        "system_outcome",
        "evidence_useful",
        "outcome_clear",
        "source_links_helpful",
        "trust_system",
        "comment",
    ],
)

comments = joined[
    joined["comment"].notna()
    & (joined["comment"].str.strip() != "")
][comment_columns].copy()

def make_clean_table(worksheet):
    display_headers = {
        "participant_id": "Participant ID",
        "claim_id": "Claim ID",
        "claim_group": "Claim Group",
        "claim_text": "Claim Text",
        "expected_category": "Expected Category",
        "system_outcome": "System Outcome",
        "evidence_useful": "Evidence Useful",
        "outcome_clear": "Outcome Clear",
        "source_links_helpful": "Source Links Helpful",
        "trust_system": "Trust System",
        "comment": "Comment",
        "self_claim_feedback_rows": "Self Claim Feedback Rows",
        "avg_self_evidence_useful_score": "Avg Self Evidence Useful",
        "avg_self_outcome_clear": "Avg Self Outcome Clear",
        "avg_self_source_links_helpful": "Avg Self Source Links",
        "avg_self_trust_system": "Avg Self Trust",
        "avg_evidence_useful_score": "Avg Evidence Useful",
        "avg_outcome_clear": "Avg Outcome Clear",
        "avg_source_links_helpful": "Avg Source Links",
        "avg_trust_system": "Avg Trust",
        "feedback_rows": "Feedback Rows",
        "feedback_count": "Feedback Count",
        "correct_count": "Correct Count",
        "tech_background": "Tech Background",
        "used_fact_checking_tool": "Used Fact Checking Tool",
        "used_ai_tool": "Used AI Tool",
        "age": "Age",
        "online_reliability_confidence": "Online Reliability Confidence",
        "evidence_useful_score": "Evidence Useful Score",
    }

    worksheet.freeze_panes = "A2"

    for column_number in range(1, worksheet.max_column + 1):
        header_cell = worksheet.cell(1, column_number)

        if header_cell.value is not None:
            header_cell.value = display_headers.get(
                header_cell.value,
                str(header_cell.value).replace("_", " ").title(),
            )

        column_letter = header_cell.column_letter
        header_length = len(str(header_cell.value)) if header_cell.value else 10

        worksheet.column_dimensions[column_letter].width = min(
            max(header_length + 4, 14),
            35,
        )
# Save outputs
with pd.ExcelWriter(
    OUTPUT_DIR / "User_Evaluation_Results.xlsx",
    engine="openpyxl"
) as writer:
    joined_display_columns = [
    "participant_id",
    "claim_id",
    "claim_group",
    "claim_text",
    "expected_category",
    "system_outcome",
    "evidence_useful",
    "outcome_clear",
    "source_links_helpful",
    "trust_system",
    "comment",
]

    joined[joined_display_columns].to_excel(writer, sheet_name="Joined Data", index=False)

    participant_summary.to_excel(writer, sheet_name="Participants", index=False)

    prepared_claim_summary.to_excel(writer, sheet_name="Prepared Claims", index=False)

    self_claim_summary.to_excel(writer, sheet_name="Self Claims", index=False)

    background_group_summary.to_excel(writer, sheet_name="Background", index=False)

    evidence_usefulness_summary.to_excel(writer, sheet_name="Evidence", index=False)

    correlations_display = correlations.copy()

    correlations_display.index = correlations_display.index.str.replace("_", " ").str.title()
    correlations_display.columns = correlations_display.columns.str.replace("_", " ").str.title()

    correlations_display = correlations_display.reset_index()
    correlations_display = correlations_display.rename(columns={"index": "Metric"})
    correlations_display.to_excel(writer,sheet_name="Correlations",index=False,)

    comments.to_excel(writer, sheet_name="Comments", index=False)
    for worksheet in writer.book.worksheets:
        make_clean_table(worksheet)


print("User evaluation analysis complete.")
print(f"Participants analysed: {joined['participant_id'].nunique()}")
print(f"Task feedback rows analysed: {len(joined)}")
print(f"Prepared-claim feedback rows: {len(prepared_rows)}")
print(f"Self-claim feedback rows: {len(self_rows)}")
print(f"Outputs saved to: {OUTPUT_DIR}")