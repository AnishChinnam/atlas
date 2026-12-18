def failure_rate(failed, total):
    """Return a percentage rounded to two decimals. Raise ValueError if
    total is zero or negative, failed is negative, or failed exceeds total."""
    raise NotImplementedError


def summarize(checks):
    """Given a list of dictionaries with a boolean 'ok' key, return
    (number_failed, total). An empty list should return (0, 0)."""
    raise NotImplementedError


def alerts(services, limit):
    """Given a dictionary mapping names to lists of checks, return a sorted
    list of service names whose rounded failure rate is strictly above limit.
    Skip empty lists. Reuse the first two functions."""
    raise NotImplementedError
