def escalate(failed, requests, limit_pct):
    """Escalate when the failure rate strictly exceeds limit_pct."""
    return 100 * failed > limit_pct * requests
