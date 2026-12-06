"""Compare complete repeat-2 outputs for the ten planetary and diplomacy archives."""
import argparse
from collections import Counter

from classic_smac.edition_matrix import CLASSIC_SHA256, SMAX_SHA256, evidence, shared_key
from compare import iter_differences
from protocol import ProtocolError, canonical

PEERS = {
    "ecology": ("planet-events-native", "planet-events-climate"),
    "pods-rules": ("planet-events-pods", "planet-events-rules"),
    "stacks": ("planet-events-stacks",),
    "diplomacy": tuple("diplomacy-deep-" + topic for topic in ("treaty", "trade", "probe", "acquisition")),
    "diplomacy-council": ("diplomacy-deep-council",),
}
COLUMNS = ("shared equal", "shared different", "projection equal", "projection different", "SMAX only", "Classic only")


def projection(topic, case):
    """Identify supplied controls or observation boundaries specific to one edition."""
    data = case["input"]
    if topic == "stacks":
        if data["operation"] == "design":
            reasons = []
            if data["expansion"]:
                reasons.append("Expansion rules enabled in SMAX")
            if 14 <= data["slot"] <= 22:
                reasons.append("Predefined SMAX design slot has no Classic stock design")
            if data["weapon"] >= 12 or data["armor"] >= 10 or data["ability_bits"] & 0x1F000000:
                reasons.append("Component ID has a different or absent stock definition in Classic")
            return tuple(reasons)
        if data["operation"] == "sensor":
            reasons = ["Classic inline tile test paired with the SMAX sensor helper and its distance cache"]
            if any(base["survey"] for base in data["bases"]):
                reasons.append("Geosynchronous Survey Pod unavailable in Classic")
            return tuple(reasons)
        return ()
    if topic == "diplomacy-council":
        if data["mode"] == "agenda" and data["alien_mask"]:
            return ("Progenitor participants unavailable in Classic",)
        return ()
    if topic == "pods-rules":
        from .pods_scope import projection as classify
    elif topic == "ecology":
        from .ecology_scope import projection as classify
    else:
        from .diplomacy_scope import projection as classify
    return classify(case)


def records(stem, edition):
    if edition == "classic":
        return evidence(f"cases/classic-smac-pe-{stem}.json", f"observations/smac-gog-classic-pe-{stem}.json",
                        CLASSIC_SHA256)
    return evidence(f"cases/{stem}.json", f"observations/smacx-gog-2.0-{stem}.json", SMAX_SHA256)


def compare_pair(topic, classic, expansion):
    """Require both case identity and typed semantic inputs before comparing outputs."""
    case, left = classic
    peer, right = expansion
    if case["id"] != peer["id"] or shared_key(case) != shared_key(peer):
        raise ProtocolError(f"edition input mismatch for {peer['id']}")
    reasons = projection(topic, case)
    delta = list(iter_differences(left, right))
    return {"scope": "projection" if reasons else "shared", "reasons": list(reasons),
            "status": "different" if delta else "equal", "differences": delta}


def matrix(topic):
    cases, outputs = records(topic, "classic")
    classic = {case["id"]: case for case in cases}
    seen = set()
    for source in PEERS[topic]:
        peers, right = records(source, "smax")
        for peer in peers:
            identity = peer["id"]
            if identity in seen:
                raise ProtocolError(f"ambiguous SMAX case ID in {topic}: {identity}")
            seen.add(identity)
            row = {"suite": topic, "source": source, "id": identity, "algorithm": peer["algorithm"]}
            case = classic.get(identity)
            if case is None:
                yield dict(row, status="SMAX only")
                continue
            yield row | compare_pair(topic, (case, outputs[identity]), (peer, right[identity]))
    for identity in sorted(classic.keys() - seen):
        yield {"suite": topic, "source": None, "id": identity, "algorithm": classic[identity]["algorithm"],
               "status": "Classic only"}


def summary(rows):
    counts = {}
    total = Counter()
    for row in rows:
        key = (row["suite"], row["source"])
        status = " ".join(filter(None, (row.get("scope"), row["status"])))
        counts.setdefault(key, Counter())[status] += 1
        total[status] += 1
    lines = ["| Classic suite | SMAX archive | Shared equal | Shared different | Projection equal | Projection different | SMAX only | Classic only |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for (topic, peer), count in [*counts.items(), (("**Total**", ""), total)]:
        cells = " | ".join(f"{count[k]:,}" for k in COLUMNS)
        label = "Classic control" if peer is None else peer
        lines.append(f"| {topic} | {label} | {cells} |")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=PEERS, action="append")
    parser.add_argument("--rows", choices=("all", "equal", "different", "SMAX only", "Classic only"))
    args = parser.parse_args()
    rows = (row for topic in args.suite or PEERS for row in matrix(topic))
    if args.rows:
        for row in rows:
            if args.rows in ("all", row["status"]):
                print(canonical(row))
    else:
        print(summary(rows))


if __name__ == "__main__":
    main()
