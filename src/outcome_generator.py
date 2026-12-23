import math
import re
from collections import Counter


STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "by",
    "for", "from", "in", "is", "it", "its", "of", "on", "or", "that",
    "the", "to", "was", "were", "with", "this", "these", "those", "their",
}

NEGATION_WORDS = {"not", "never", "no", "none", "without", "n't"}

RELATION_PATTERNS = [
    ("capital", r"\b(?:the\s+)?capital of (?P<subject>[a-zA-Z .'-]+?) is (?P<object>[a-zA-Z .'-]+)"),
    ("located_in", r"\b(?P<subject>[a-zA-Z .'-]+?) (?:is|was) located in (?P<object>[a-zA-Z .'-]+)"),
    ("is_in", r"\b(?P<subject>[a-zA-Z .'-]+?) (?:is|was) in (?P<object>[a-zA-Z .'-]+)"),
    ("born_in", r"\b(?P<subject>[a-zA-Z .'-]+?) (?:was )?born in (?P<object>[a-zA-Z .'-]+)"),
    ("founded_in", r"\b(?P<subject>[a-zA-Z .'-]+?) (?:was )?(?:founded|established|created|formed) in (?P<object>\d{3,4})"),
    ("released_by", r"\b(?P<subject>[a-zA-Z0-9 .'-]+?) (?:was )?(?:released|published) by (?P<object>[a-zA-Z0-9 .,'&-]+)"),
    ("worked_with", r"\b(?P<subject>[a-zA-Z .'-]+?) worked with (?P<object>[a-zA-Z .,'&-]+)"),
    ("spoken_in", r"\b(?P<subject>[a-zA-Z .'-]+?) (?:is )?(?:not )?spoken in (?P<object>[a-zA-Z .'-]+)"),
]


def tokenize(text):
    return [
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if token not in STOPWORDS
    ]


def calculate_relevance_score(claim, sentence):
    claim_tokens = Counter(tokenize(claim))
    sentence_tokens = Counter(tokenize(sentence))

    shared_tokens = set(claim_tokens) & set(sentence_tokens)
    numerator = sum(claim_tokens[token] * sentence_tokens[token] for token in shared_tokens)

    claim_norm = math.sqrt(sum(count * count for count in claim_tokens.values()))
    sentence_norm = math.sqrt(sum(count * count for count in sentence_tokens.values()))

    if claim_norm == 0 or sentence_norm == 0:
        return 0.0

    return round(numerator / (claim_norm * sentence_norm), 3)


def has_negation(text):
    return any(token in NEGATION_WORDS for token in tokenize(text))


def shared_content_tokens(claim, sentence):
    return set(tokenize(claim)) & set(tokenize(sentence))


def has_enough_topic_overlap(claim, sentence, minimum_shared_tokens=2):
    return len(shared_content_tokens(claim, sentence)) >= minimum_shared_tokens


def get_numbers(text):
    return set(re.findall(r"\d+", text))


def contains_claim_numbers(claim, sentence):
    claim_numbers = get_numbers(claim)
    sentence_numbers = get_numbers(sentence)

    if not claim_numbers:
        return True

    return claim_numbers.issubset(sentence_numbers)


def has_conflicting_numbers(claim, sentence):
    claim_numbers = get_numbers(claim)
    sentence_numbers = get_numbers(sentence)

    if not claim_numbers or not sentence_numbers:
        return False

    return claim_numbers.isdisjoint(sentence_numbers)


def clean_relation_text(value):
    value = re.sub(r"\s+", " ", value.lower()).strip()
    return value.rstrip(".,;:!? )]")


def extract_relation(text):
    for relation_type, pattern in RELATION_PATTERNS:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return {
                "type": relation_type,
                "subject": clean_relation_text(match.group("subject")),
                "object": clean_relation_text(match.group("object")),
            }
    return None


def relation_objects_conflict(claim_relation, sentence_relation):
    if not claim_relation or not sentence_relation:
        return False

    if claim_relation["type"] != sentence_relation["type"]:
        return False

    claim_subject_tokens = set(tokenize(claim_relation["subject"]))
    sentence_subject_tokens = set(tokenize(sentence_relation["subject"]))

    if claim_subject_tokens and sentence_subject_tokens:
        if len(claim_subject_tokens & sentence_subject_tokens) == 0:
            return False

    return claim_relation["object"] != sentence_relation["object"]


def sentence_contains_relation_object(sentence, relation):
    if not relation:
        return True

    return relation["object"] in sentence.lower()


def support_is_strong_enough(claim, sentence, relevance_score, claim_relation):
    shared_tokens = shared_content_tokens(claim, sentence)

    if relevance_score < 0.12:
        return False

    if not contains_claim_numbers(claim, sentence):
        return False

    if claim_relation and sentence_contains_relation_object(sentence, claim_relation):
        return True

    if get_numbers(claim) and contains_claim_numbers(claim, sentence):
        if len(shared_tokens) >= 1:
            return True

    if len(shared_tokens) >= 2 and relevance_score >= 0.18:
        return True

    return False


def classify_evidence_relation(claim, sentence, relevance_score):
    if relevance_score < 0.12:
        return "NOT ENOUGH INFO"

    if not has_enough_topic_overlap(claim, sentence):
        return "NOT ENOUGH INFO"

    claim_relation = extract_relation(claim)
    sentence_relation = extract_relation(sentence)

    if has_conflicting_numbers(claim, sentence):
        return "REFUTES"

    if has_negation(claim) != has_negation(sentence):
        return "REFUTES"

    if relation_objects_conflict(claim_relation, sentence_relation):
        return "REFUTES"

    if support_is_strong_enough(claim, sentence, relevance_score, claim_relation):
        return "SUPPORTS"

    return "NOT ENOUGH INFO"


def generate_basic_outcome(claim, wikipedia_results, top_k=5):
    evidence_sentences = []

    for source in wikipedia_results:
        for sentence in source.get("sentences", []):
            relevance_score = calculate_relevance_score(claim, sentence)

            if relevance_score > 0:
                relation = classify_evidence_relation(claim, sentence, relevance_score)

                evidence_sentences.append({
                    "title": source["title"],
                    "url": source["url"],
                    "sentence": sentence,
                    "relevance_score": relevance_score,
                    "relation": relation,
                })

    evidence_sentences.sort(key=lambda item: item["relevance_score"], reverse=True)
    top_evidence = evidence_sentences[:top_k]

    supports = [
        item for item in top_evidence
        if item["relation"] == "SUPPORTS"
    ]

    refutes = [
        item for item in top_evidence
        if item["relation"] == "REFUTES"
    ]

    if refutes:
        best_refute = max(refutes, key=lambda item: item["relevance_score"])
        outcome = "Contradicted"
        explaination = (
            "The system found relevant evidence that appears to contradict the claim. "
            f"The strongest contradicting evidence has relevance score {best_refute['relevance_score']}."
        )

    elif supports:
        best_support = max(supports, key=lambda item: item["relevance_score"])
        outcome = "Supported"
        explaination = (
            "The system found relevant evidence that appears to support the claim. "
            f"The strongest supporting evidence has relevance score {best_support['relevance_score']}."
        )

    elif top_evidence:
        outcome = "Insufficient evidence"
        explaination = (
            "The system found related evidence, but it did not clearly support or contradict the claim."
        )

    else:
        outcome = "Insufficient evidence"
        explaination = "No relevant evidence sentences were found."

    return {
        "outcome": outcome,
        "explaination": explaination,
        "evidence": top_evidence,
    }
