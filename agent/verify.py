def check(draft, answer):
    """Conservative acceptance gate. Exact source lines only."""
    if not draft:
        return "skipped"
    lines = set(answer.splitlines())
    given = set(draft.strip().splitlines())
    if given - lines:
        return "unverified"
    return "complete" if given == lines else "partial"
