import re


QUESTION_STARTERS = {
    "who", "what", "when", "where", "why", "how"
}

OPINION_MARKERS = {
    "i think",
    "i believe",
    "in my opinion",
    "i feel",
    "best",
    "worst",
    "beautiful",
    "ugly",
    "amazing",
    "terrible",
    "boring",
}


def normalise_claim_text(claim):
    """
    Cleans extra spaces from the claim.
    """
    return re.sub(r"\s+", " ", claim).strip()


def get_first_word(text):
    """
    Gets the first word from the claim.
    """
    words = re.findall(r"[a-zA-Z]+", text.lower())

    if not words:
        return ""

    return words[0]


def contains_opinion_marker(text):
    """
    Checks whether the claim contains obvious subjective/opinion words.
    """
    lowered_text = text.lower()

    return any(marker in lowered_text for marker in OPINION_MARKERS)


def analyse_claim(claim):
    """
    Decides whether a user input is suitable for EvidenceLens verification.

    This version is deliberately less strict because FEVER-style claims can be
    short and varied. The function only blocks clear questions, opinions, empty
    input, and very vague input.
    """
    clean_claim = normalise_claim_text(claim)

    if not clean_claim:
        return {
            "claim": clean_claim,
            "claim_type": "Empty input",
            "checkability": "Not checkable",
            "reason": "No claim was entered.",
        }

    first_word = get_first_word(clean_claim)

    if clean_claim.endswith("?") or first_word in QUESTION_STARTERS:
        return {
            "claim": clean_claim,
            "claim_type": "Question",
            "checkability": "Not checkable",
            "reason": "The input is phrased as a question, not a factual claim.",
        }

    if contains_opinion_marker(clean_claim):
        return {
            "claim": clean_claim,
            "claim_type": "Opinion or subjective statement",
            "checkability": "Not checkable",
            "reason": "The input contains subjective wording, so it cannot be verified as a factual claim.",
        }

    word_count = len(re.findall(r"[a-zA-Z0-9]+", clean_claim))

    if word_count < 3:
        return {
            "claim": clean_claim,
            "claim_type": "Too short or vague",
            "checkability": "Not checkable",
            "reason": "The input is too short or vague to verify reliably.",
        }

    return {
        "claim": clean_claim,
        "claim_type": "Factual or factual-style claim",
        "checkability": "Checkable",
        "reason": "The input is treated as a claim that can be compared with retrieved evidence.",
    }