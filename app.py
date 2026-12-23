import os
import hmac
import streamlit as st
import random
from src.claim_analyser import analyse_claim
from src.wikipedia_retriever import search_wikipedia
from src.outcome_generator import generate_basic_outcome
from src.database import(
    initialise_database,
    save_consent,
    save_participant_background,
    save_claim_result,
    save_task_feedback,
    get_claim_history,
    get_all_rows,
    export_table_to_csv,
    get_next_self_claim_id
)
st.set_page_config(
    page_title="EvidenceLens",
    layout="wide"
)

CONSENT_POINTS = [
    "I have read and understood the Participant Information Sheet.",
    "I understand what I will be asked to do in this study.",
    "I understand that I will complete a short pre-study background section before using the prototype.",
    "I understand that I will use the EvidenceLens prototype to check prepared factual claims and one factual claim of my own choice.",
    "I understand that I will complete short task-level feedback after each claim.",
    "I understand that participation is voluntary and that I may stop at any time without giving a reason.",
    "I understand what data will be collected and how the data will be used.",
    "I understand that my study responses will be identified using a participant code, such as P01, rather than my name.",
    "I understand that I should not enter personal, medical, political, offensive, private, or sensitive claims into the prototype.",
    "I understand that anonymised results and quotes may be used in the final project report.",
    "I understand that I may request removal of my data before the stated withdrawal deadline, where my data can still be identified by participant code.",
    "I am aged 18 or over.",
    "I voluntarily agree to take part in this study.",
]

if "consent_confirmed" not in st.session_state:
    st.session_state.consent_confirmed = False
initialise_database()

PREPARED_CLAIMS={
    "C01":{"claim":"The NHS was founded in 1948.","expected_category":"Supported"},
    "C02":{"claim":"The capital of France is Paris.","expected_category":"Supported"},
    "C03":{"claim":"The Eiffel Tower is in Berlin.","expected_category":"Contradicted"},
    "C04":{"claim":"St. Anger was only released by Capitol Records.","expected_category":"Contradicted"},
    "C05":{"claim":"David Packouz is a drummer.","expected_category":"Insufficient evidence"},
    "C06":{"claim":"There is a convicted statutory rapist called Chinatown's writer.","expected_category":"Insufficient evidence"}
}

if "claim_history" not in st.session_state:
    st.session_state.claim_history = []
if "show_background_form" not in st.session_state:
    st.session_state.show_background_form= True
if "background_saved" not in st.session_state:
    st.session_state.background_saved= False
if "feedback_saved_message" not in st.session_state:
    st.session_state.feedback_saved_message= ""
if "feedback_saved_for_current_claim" not in st.session_state:
    st.session_state.feedback_saved_for_current_claim = False
if "current_claim_data" not in st.session_state:
    st.session_state.current_claim_data=None
if "current_generated_result" not in st.session_state:
    st.session_state.current_generated_result=None
if "feedback_form_version" not in st.session_state:
    st.session_state.feedback_form_version=0
if "participant_ready" not in st.session_state:
    st.session_state.participant_ready = False
if "assigned_claim_order" not in st.session_state:
    st.session_state.assigned_claim_order = []
if "current_task_index" not in st.session_state:
    st.session_state.current_task_index = 0
if "researcher_mode" not in st.session_state:
    st.session_state.researcher_mode = False

if not st.session_state.consent_confirmed:
    st.title("Consent Form")
    st.subheader(
        "EvidenceLens: A Local Evidence-Based Claim-Verification Tool Using Wikipedia Evidence"
    )

    participant_id = st.text_input("Participant ID",placeholder="Example: P01",key="consent_participant_id")

    st.write("Please confirm the following:")

    for index, point in enumerate(CONSENT_POINTS, start=1):
        st.write(f"{index}. {point}")

    consent_agreed = st.checkbox("I agree to all the above points.",key="consent_agreed")

    if st.button("Confirm"):
        if not participant_id.strip():
            st.error("Please enter the participant ID provided by the researcher.")
        elif consent_agreed:
            participant_id = participant_id.strip()
            save_consent(participant_id, True)
            st.session_state.participant_id = participant_id
            st.session_state.consent_confirmed = True
            st.rerun()
        else:
            st.error("Please tick the consent box before continuing.")

    st.stop()

st.sidebar.header("Researcher Controls")

if st.sidebar.button("Start New Participant"):
    st.session_state.consent_confirmed = False
    st.session_state.participant_id = ""
    st.session_state.consent_participant_id = ""
    st.session_state.consent_agreed = False

    st.session_state.participant_ready = False
    st.session_state.show_background_form = True
    st.session_state.background_saved = False

    st.session_state.assigned_claim_order = []
    st.session_state.current_task_index = 0
    st.session_state.current_claim_data = None
    st.session_state.current_generated_result = None
    st.session_state.claim_history = []

    st.session_state.feedback_saved_message = ""
    st.session_state.feedback_saved_for_current_claim = False
    st.session_state.feedback_form_version += 1

    st.rerun()

configured_password = os.environ.get("EVIDENCELENS_RESEARCHER_PASSWORD")
st.session_state.researcher_mode = False
if configured_password:
    researcher_password = st.sidebar.text_input("Researcher password", type="password")
    st.session_state.researcher_mode = hmac.compare_digest(
        researcher_password.encode("utf-8"), configured_password.encode("utf-8")
    )

if not st.session_state.participant_ready:
    st.title("EvidenceLens Pre-Study Background")

    st.write(
        "Please complete this short background section before using the EvidenceLens prototype. "
        "This information is anonymous and will be stored using your participant ID."
    )
    participant_id = st.session_state.participant_id
    st.write("Participant ID:", participant_id)
    age= st.number_input("Age",min_value=18,max_value=100,step=1)
    tech_background=st.radio("Do you have a technology/computing background?",["Yes", "No", "Prefer not to say"],horizontal=True)
    source_checking_frequency=st.selectbox("How often do you check online information using sources/links",["Never","Rarely","Sometimes","Often","Very often"])
    st.caption("Scale: 1 = Not confident at all, 5 = Very confident")
    online_reliability_confidence=st.slider("How confident are you in judging for the online information reliability?",min_value=1,max_value=5,value=3)
    used_fact_checking_tool=st.radio("Have you used a fact-checking tool/website before?",["Yes","No","Not sure"],horizontal=True)
    used_ai_tool=st.radio("Have you used AI tools before?",["Yes","No","Not sure"],horizontal=True)
    if st.button("Start Prototype"):
        if not participant_id.strip():
            st.error("Please enter the participant ID provided by the researcher.")
        else:
            save_participant_background(
                participant_id.strip(),
                age,
                tech_background,
                source_checking_frequency,
                online_reliability_confidence,
                used_fact_checking_tool,
                used_ai_tool
            )

            st.session_state.participant_id = participant_id.strip()
            st.session_state.participant_ready = True
            st.session_state.assigned_claim_order = random.sample(
                list(PREPARED_CLAIMS.keys()),
                len(PREPARED_CLAIMS)
            )
            st.session_state.current_task_index = 0
            st.rerun()

    st.stop()

st.title("EvidenceLens")
st.subheader("Local Evidence-Based Claim Verification Prototype")
st.write(
    "Enter a factual claim. The prototype will search Wikipedia and show "
    "retrieved evidence snippets with source links."
)


participant_id = st.session_state.participant_id.strip()
is_technical_eval = participant_id.upper() == "TECH_EVAL"

if is_technical_eval:
    total_prepared_claims = 0
    self_claim_limit = 100
else:
    total_prepared_claims = len(PREPARED_CLAIMS)
    self_claim_limit = 1  # or 2, depending on your study design

total_tasks = total_prepared_claims + self_claim_limit

if st.session_state.current_task_index < total_prepared_claims:
    claim_id = st.session_state.assigned_claim_order[st.session_state.current_task_index]
    claim = PREPARED_CLAIMS[claim_id]["claim"]
    expected_category = PREPARED_CLAIMS[claim_id]["expected_category"]
    claim_mode = "Prepared claim"

    st.info(
        f"Prepared claim {st.session_state.current_task_index + 1} of {total_prepared_claims}"
    )
    st.write("Claim to check:")
    st.subheader(claim)

else:
    self_claim_number = (st.session_state.current_task_index - total_prepared_claims + 1)
    claim_id = get_next_self_claim_id(participant_id)
    expected_category = "Unknown"
    claim_mode = "Participant's own claim"

    st.info("Prepared claims completed. Please enter one factual claim of your own.")
    claim = st.text_area(
        "Enter your own factual claim",
        placeholder="Example: The Moon orbits the Earth."
    )

if st.button("Check Claim"):
    if not participant_id.strip():
        st.error("Please enter participant ID before checking a claim.")

    elif not claim.strip():
        st.error("Please enter a claim first.")

    else:
        clean_claim = claim.strip()

        claim_analysis = analyse_claim(claim)
        clean_claim = claim_analysis["claim"]

        if claim_analysis["checkability"] != "Checkable":
            st.session_state.current_claim_data = {
                "participant_id": participant_id.strip(),
                "claim_id": claim_id,
                "claim_text": clean_claim,
                "claim_mode": claim_mode,
                "expected_category": expected_category,
                "claim_analysis": claim_analysis,
            }

            st.session_state.current_generated_result = {
                "outcome": "Not checkable",
                "explaination": claim_analysis["reason"],
                "evidence": [],
            }

            st.warning("This input is not checkable.")
            save_claim_result(
                participant_id.strip(),
                claim_id,
                clean_claim,
                claim_mode,
                expected_category,
                "Not checkable",
                claim_analysis["reason"],
                []
                )
            st.stop()

        with st.spinner("Searching Wikipedia for evidence"):
            evidence_results = search_wikipedia(clean_claim)
            generated_result = generate_basic_outcome(clean_claim, evidence_results)

        save_claim_result(
            participant_id.strip(),
            claim_id,
            clean_claim,
            claim_mode,
            expected_category,
            generated_result["outcome"],
            generated_result.get("explaination", ""),
            generated_result["evidence"]
        )

        st.session_state.current_claim_data = {
            "participant_id": participant_id.strip(),
            "claim_id": claim_id,
            "claim_text": clean_claim,
            "claim_mode": claim_mode,
            "expected_category": expected_category,
        }

        st.session_state.current_generated_result = generated_result
        st.session_state.feedback_saved_message = ""
        st.session_state.feedback_saved_for_current_claim = False
        st.session_state.feedback_form_version += 1
        st.session_state.claim_history.append({
            "claim_id": claim_id,
            "claim": clean_claim,
            "outcome": generated_result["outcome"]
        })
        st.success("Claim checked. Please review the evidence and submit feedback.")

if st.session_state.current_claim_data and st.session_state.current_generated_result:
    current_claim = st.session_state.current_claim_data
    generated_result = st.session_state.current_generated_result
    clean_claim = current_claim["claim_text"]
    outcome = generated_result["outcome"]

    st.success("Claim received.")
    st.write("Claim:", clean_claim)

    with st.expander("### Claim Analysis",expanded=True):
        claim_analysis = current_claim.get("claim_analysis")

        if claim_analysis:
            st.write("Type:", claim_analysis["claim_type"])
            st.write("Checkability:", claim_analysis["checkability"])
            st.write("Reason:", claim_analysis["reason"])
        else:
            st.write("Type: Factual claim")
            st.write("Checkability: Checkable")


    if st.session_state.researcher_mode:
        with st.expander("### Researcher Search Details", expanded=False):
            st.write("Evidence Source: Wikipedia")
            st.write("Search query:", clean_claim)
            st.write("Claim ID:", current_claim["claim_id"])
            st.write("Claim Type:", current_claim["claim_mode"])
            st.write("Expected category:", current_claim["expected_category"])


    with st.expander("### Wikipedia Evidence",expanded=True):
        if generated_result["evidence"]: 
            for index,evidence in enumerate(generated_result["evidence"],start=1):
                with st.container(border=True):
                    st.markdown(f"#### Source{index}: [{evidence['title']}]({evidence['url']})") 
                    st.write(evidence["sentence"])
                    st.write("Relevance score:", evidence["relevance_score"])
                    st.write("Evidence relation:", evidence["relation"])
        else:
            st.warning("No clear Wikipedia evidence was found.")


    with st.expander("### Outcome",expanded=True):
        outcome=generated_result["outcome"]
        if outcome=="Supported":
            st.success(f"Outcome:{outcome}")
        elif outcome=="Contradicted":
            st.error(f"Outcome:{outcome}")
        else:
            st.warning(f"Outcome:{outcome}")

    with st.expander("4. Outcome Explaination", expanded=True):
       st.write(generated_result["explaination"])

    with st.expander("5. User Feedback", expanded=True):
        st.write("This section will be used during the user evaluation.")
        key_suffix = str(st.session_state.feedback_form_version)

        if st.session_state.feedback_saved_message:
            st.success(st.session_state.feedback_saved_message)

        if st.session_state.feedback_saved_for_current_claim:
            st.info(
            "Feedback has already been saved for this claim. "
            "Please continue to the next claim."
            )
        else:
            with st.form(key=f"feedback_form_{key_suffix}"):
                evidence_useful = st.radio(
                    "Was the evidence useful?",
                    ["Yes", "Partly", "No"],
                    horizontal=True,
                    key=f"evidence_useful_feedback_{key_suffix}"
                )
                st.caption("Scale: 1 = Not clear at all, 5 = Very clear")
                outcome_clear = st.slider(
                    "Was the outcome explanation clear?",
                    min_value=1,
                    max_value=5,
                    value=3,
                    key=f"outcome_clear_feedback_{key_suffix}"
                )
                st.caption("Scale: 1 = Not trustful, 5 = Very trustful")
                trust_system = st.slider(
                    "Did you trust the system outcome?",
                    min_value=1,
                    max_value=5,
                    value=3,
                    key=f"trust_system_feedback_{key_suffix}"
                )
                st.caption("Scale: 1 = Not helpful at all, 5 = Very helpful")
                source_links_helpful = st.slider(
                    "Did the source links help you understand the result?",
                    min_value=1,
                    max_value=5,
                    value=3,
                    key=f"source_links_helpful_feedback_{key_suffix}"
                )

                comment = st.text_area(
                    "Optional comment",
                    placeholder="Write any comment about the evidence or result.",
                    key=f"comment_feedback_{key_suffix}"
                )

                submitted_feedback = st.form_submit_button("Submit Feedback")

            if submitted_feedback:
                save_task_feedback(
                    current_claim["participant_id"],
                    current_claim["claim_id"],
                    current_claim["claim_text"],
                    current_claim["expected_category"],
                    outcome,
                    evidence_useful,
                    outcome_clear,
                    source_links_helpful,
                    trust_system,
                    comment
                )

                st.session_state.current_task_index += 1
                st.session_state.current_claim_data = None
                st.session_state.current_generated_result = None
                st.session_state.feedback_saved_message = (
                    "Feedback saved. Please continue to the next claim."
                )
                st.session_state.feedback_form_version += 1
                st.rerun()

    if st.session_state.researcher_mode:
        with st.expander("6. Claim History", expanded=False):
            st.write("Claim history for the current participant")
            if participant_id.strip():
                history= get_claim_history(participant_id.strip())
                if history:
                    st.table(history)
                else:
                    st.info("No saved claim history for the participant yet.")
            else:
                st.info("Enter participant ID to view claim history.")
else:
    with st.expander("1. Claim Analysis", expanded=False):
        st.info("Claim analysis will appear here after checking a claim.")

    with st.expander("2. Search Details", expanded=False):
        st.info("Wikipedia search details will appear here.")

    with st.expander("3. Retrieved Wikipedia Evidence", expanded=False):
        st.info("Evidence snippets and source links will appear here.")

    with st.expander("4. Outcome Explaination", expanded=False):
        st.info("The outcome explaination will appear here.")

    with st.expander("5. User Feedback", expanded=False):
        st.info("The feedback form will appear here.")

    if st.session_state.researcher_mode:
        with st.expander("6. Claim History", expanded=False):
            st.write("Claim history for the current participant")
            history = get_claim_history(participant_id)
            if history:
                st.table(history)
            else:
                st.info("No saved claim history for this participant yet.")

if st.session_state.researcher_mode:
    with st.expander("7. Evaluation Data Viewer", expanded=False):
        table_name = st.selectbox(
            "Choose data table",
            ["participant_background", "claim_results", "task_feedback"]
        )

        columns, rows = get_all_rows(table_name)

        if rows:
            st.dataframe(
                [dict(zip(columns, row)) for row in rows],
                use_container_width=True
            )
        else:
            st.info("No data saved in this table yet.")

        if st.button(f"Export {table_name} to CSV"):
            output_path = f"{table_name}.csv"
            export_table_to_csv(table_name, output_path)
            st.success(f"Exported to {output_path}")
    if st.session_state.current_task_index >= total_tasks:
        st.success("Thank you. You have completed all evaluation tasks.")
        st.write("Please let the researcher know you have finished.")
        st.stop()
