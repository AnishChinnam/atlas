def failure_rate(failed, total):
    if total <= 0 or failed < 0 or failed > total:
        raise ValueError("Invalid counts")
    return round(failed / total * 100, 2)


def summarize(checks):
    failed = 0
    for check in checks:
        if not check["ok"]:
            failed += 1
    return failed, len(checks)


def alerts(services, limit):
    result = []
    for name, checks in services.items():
        failed, total = summarize(checks)
        if total and failure_rate(failed, total) > limit:
            result.append(name)
    return sorted(result)
