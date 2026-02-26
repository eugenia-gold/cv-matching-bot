def compute_ats_score(cv_text: str, keywords: list[str]) -> int:
    """Returns integer percentage 0-100 of how many keywords appear in cv_text."""
    if not keywords:
        return 0
    cv_lower = cv_text.lower()
    matched = sum(1 for kw in keywords if kw.lower() in cv_lower)
    return round(matched / len(keywords) * 100)
