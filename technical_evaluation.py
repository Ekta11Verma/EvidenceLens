import sqlite3
import pandas as pd
import re

DATABASE_PATH = "evidencelens_evaluation.db"
OUTPUT_DIR = "technical_data_with_outputs"
TECHNICAL_CLAIMS_PATH = f"{OUTPUT_DIR}/technical_evaluation_claims.csv"
TECHNICAL_EXCEL_OUTPUT = f"{OUTPUT_DIR}/Technical_Evaluation_Results.xlsx"


TECH_PARTICIPANT_ID = "TECH_EVAL"


def normalise_label(label):
    if pd.isna(label):
        return ""

    label = str(label).strip().lower()
    label = label.replace("_", " ")
    label = label.replace("-", " ")
    label = re.sub(r"[^a-z\s]", "", label)
    label = re.sub(r"\s+", " ", label).strip()

    label_map = {
        "supports": "supported",
        "support": "supported",
        "supported": "supported",

        "refutes": "contradicted",
        "refute": "contradicted",
        "refuted": "contradicted",
        "contradicts": "contradicted",
        "contradict": "contradicted",
        "contradicted": "contradicted",

        "not enough info": "insufficient evidence",
        "not enough information": "insufficient evidence",
        "not enough evidence": "insufficient evidence",
        "insufficient evidence": "insufficient evidence",
        "insufficient": "insufficient evidence",
        "nei": "insufficient evidence",

        "not checkable": "not checkable",
    }

    return label_map.get(label, label)


technical_claims = pd.read_csv(TECHNICAL_CLAIMS_PATH)

with sqlite3.connect(DATABASE_PATH) as connection:
    results = pd.read_sql_query(
        """
        SELECT
            participant_id,
            claim_id,
            claim_text,
            system_outcome,
            created_at
        FROM claim_results
        WHERE participant_id = ?
        """,
        connection,
        params=(TECH_PARTICIPANT_ID,),
    )

comparison = technical_claims.merge(
    results,
    on="claim_id",
    how="left",
    suffixes=("_expected", "_prototype"),
)

comparison["expected_normalised"] = comparison["expected_label"].apply(normalise_label)
comparison["predicted_normalised"] = comparison["system_outcome"].apply(normalise_label)

comparison["has_prediction"] = comparison["predicted_normalised"].ne("")

comparison["is_correct"] = (
    comparison["expected_normalised"] == comparison["predicted_normalised"]
)
saved_results = comparison[
    [
        "participant_id",
        "claim_id",
        "claim_text_prototype",
        "system_outcome",
        "created_at",
        "claim_text_expected",
        "expected_label",
        "source",
        "notes",
        "expected_normalised",
        "predicted_normalised",
        "is_correct",
    ]
].copy()

saved_results = saved_results.rename(
    columns={
        "claim_text_prototype": "claim_text_saved",
        "predicted_normalised": "system_normalised",
    }
)

tested_comparison = comparison[comparison["has_prediction"]].copy()

total_expected_claims = len(comparison)
tested = len(tested_comparison)
correct = tested_comparison["is_correct"].sum()
overall_accuracy = correct / tested if tested else 0

accuracy_by_label = (
    tested_comparison
    .groupby("expected_normalised")
    .agg(
        tested_claims=("claim_id", "count"),
        correct_predictions=("is_correct", "sum"),
        accuracy=("is_correct", "mean"),
    )
    .reset_index()
)

labels = [
    "supported",
    "contradicted",
    "insufficient evidence",
]

confusion_matrix = pd.crosstab(
    tested_comparison["expected_normalised"],
    tested_comparison["predicted_normalised"],
    rownames=["Expected label"],
    colnames=["Prototype prediction"],
).reindex(index=labels, columns=labels, fill_value=0)

def make_clean_table(worksheet):
    display_headers = {
        "claim_id": "Claim ID",
        "claim_text_expected": "Expected Claim Text",
        "claim_text_prototype": "Prototype Claim Text",
        "expected_label": "Expected Label",
        "system_outcome": "System Outcome",
        "expected_normalised": "Expected Normalised",
        "predicted_normalised": "Predicted Normalised",
        "has_prediction": "Has Prediction",
        "is_correct": "Is Correct",
        "tested_claims": "Tested Claims",
        "correct_predictions": "Correct Predictions",
        "accuracy": "Accuracy",
        "Expected label": "Expected Label",
        "Prototype prediction": "Prototype Prediction",
        "claim_text_saved": "Saved Claim Text",
        "created_at": "Created At",
        "source": "Source",
        "notes": "Notes",
        "system_normalised": "System Normalised",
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

confusion_matrix_display = confusion_matrix.reset_index()

with pd.ExcelWriter(
    TECHNICAL_EXCEL_OUTPUT,
    engine="openpyxl",
) as writer:
    
    saved_results.to_excel(
        writer,
        sheet_name="Saved Results",
        index=False,
    )
    comparison.to_excel(
        writer,
        sheet_name="Comparison",
        index=False,
    )

    accuracy_by_label.to_excel(
        writer,
        sheet_name="Accuracy By Label",
        index=False,
    )

    confusion_matrix_display.to_excel(
        writer,
        sheet_name="Confusion Matrix",
        index=False,
    )

    for worksheet in writer.book.worksheets:
        make_clean_table(worksheet)

print(f"Total expected technical claims: {total_expected_claims}")
print(f"Total claims tested: {tested}")
print(f"Correct predictions: {correct}")
print(f"Overall accuracy: {overall_accuracy:.3f}")

print("\nAccuracy by expected label:")
print(accuracy_by_label)

print("\nConfusion matrix counts:")
print(confusion_matrix)


mismatches = comparison[
    comparison["has_prediction"] & ~comparison["is_correct"]
][
    [
        "claim_id",
        "expected_label",
        "system_outcome",
        "expected_normalised",
        "predicted_normalised",
    ]
]

print("\nMismatches:")
print(mismatches.to_string(index=False))

print("\nSaved file:")
print(TECHNICAL_EXCEL_OUTPUT)
