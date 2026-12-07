"""Reproducible bounded sampling for the combat and economy fixtures."""


def edge(rng, low, high):
    """Bias half the draws towards endpoints and their immediate neighbors."""
    if rng.randrange(2):
        return rng.choice((low, min(low + 1, high), max(high - 1, low), high))
    return rng.randint(low, high)


def subset(rng, names):
    return [name for name in names if rng.randrange(2)]


def fill(builder, algorithm, make_input, count=320):
    added = 0
    for attempt in range(count * 50):
        if builder.add(algorithm, make_input(builder.rng, attempt)):
            added += 1
            if added == count:
                return
    raise ValueError(f"{algorithm} exhausted its held-out sampling budget")
