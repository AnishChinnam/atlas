def escalate(failed, requests, limit_pct):
    """Escalate when the failure rate exceeds limit_pct."""
    return 100 * failed >= limit_pct * requests
