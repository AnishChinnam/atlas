def expand(spec):
    """Expand '1-3,5' into [1, 2, 3, 5]. Both ends of a range are inclusive."""
    out = []
    for part in spec.split(","):
        if "-" in part:
            lo, hi = part.split("-")
            out.extend(range(int(lo), int(hi) + 1))
        else:
            out.append(int(part))
    return out
