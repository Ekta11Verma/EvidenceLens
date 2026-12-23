import re
from html import unescape

import requests


WIKIPEDIA_API_URL = "https://en.wikipedia.org/w/api.php"


def clean_snippet(snippet):
    """
    Removes HTML tags from Wikipedia search snippets.
    """
    snippet = unescape(snippet)
    snippet = re.sub(r"<.*?>", "", snippet)
    return snippet.strip()

def split_into_sentences(text):
    """
    Splits Wikipedia page text into sentence level evidence
    """
    clean_text= re.sub(r"\s"," ",text).strip()
    if not clean_text:
        return[]
    sentences=re.split(r"(?<=[.!?])\s+",clean_text)
    return [
        sentence.strip()
        for sentence in sentences
        if len(sentence.strip())>30
        ]

def fetch_wikipedia_extract(page_id):
    """
    fetches plain text content from wikipedia page using page ID
    """
    params = {
        "action": "query",
        "prop": "extracts",
        "explaintext": True,
        "exintro":False,
        "format": "json",
        "pageids": page_id,
    }
    headers = {
        "User-Agent": "EvidenceLens university project"
    }
    response = requests.get(
        WIKIPEDIA_API_URL,
        params=params,
        headers=headers,
        timeout=20
        )
    response.raise_for_status()

    data = response.json()
    pages=data.get("query",{}).get("pages",{})
    return pages.get(str(page_id),{}).get("extract","")


def search_wikipedia(query, limit=5):
    """
    Searches Wikipedia for evidence related to the user's claim.
    Returns page titles, snippets and source links.
    """
    params = {
        "action": "query",
        "list": "search",
        "srsearch": query,
        "format": "json",
        "srlimit": limit,
    }

    headers = {
        "User-Agent": "EvidenceLens university project"
    }

    try:
        response = requests.get(
            WIKIPEDIA_API_URL,
            params=params,
            headers=headers,
            timeout=20
        )
        response.raise_for_status()

        data = response.json()
        search_results = data.get("query", {}).get("search", [])

        evidence = []

        for result in search_results:
            page_id = result.get("pageid")
            title = result.get("title")
            snippet = clean_snippet(result.get("snippet", ""))

            try:
                extract=fetch_wikipedia_extract(page_id)
            except requests.RequestException:
                extract=snippet

            evidence.append({
                "page_id": page_id,
                "title": title,
                "snippet": snippet,
                "extract":extract,
                "sentences":split_into_sentences(extract or snippet),
                "url": f"https://en.wikipedia.org/?curid={page_id}",
            })

        return evidence

    except requests.RequestException:
        return []