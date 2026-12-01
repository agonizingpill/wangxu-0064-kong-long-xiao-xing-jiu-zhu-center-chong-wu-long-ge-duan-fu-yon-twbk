"""Fit the replacement-to-original bench conversion, gated by held-out sanitation batches."""
import numpy as np
from psycopg.types.json import Jsonb

from core.errors import DomainError
from core.jobs import enqueue
from domain.bench_pairs import pairs
from domain.clean_reference import rows
from domain.load_distribution import compare

MIN_PAIRS = 12
MIN_TRAIN_PAIRS = 8
FLAT_SPAN_MM = .12


def current(conn, family, lock=False):
    query = "SELECT * FROM bench_conversions WHERE rail_family=%s"
    if lock:
        query += " FOR UPDATE"
    return conn.execute(query, (family,)).fetchone()


def _line(x, y):
    slope, intercept = np.polyfit(x, y, 1)
    return float(slope), float(intercept)


def _validate(history, found):
    """Replay each sanitation batch as a hold-out and compare converted vs original findings."""
    checked, worst, mismatches = 0, 0.0, []
    for batch in sorted({row["sanitation_batch"] for row in found}):
        train = [row for row in found if row["sanitation_batch"] != batch]
        held = [row for row in found if row["sanitation_batch"] == batch]
        x = np.array([float(row["replacement_mm"]) for row in train])
        y = np.array([float(row["original_mm"]) for row in train])
        if len(train) < MIN_TRAIN_PAIRS or np.ptp(x) < FLAT_SPAN_MM:
            raise DomainError(
                409, f"Cannot validate while holding out sanitation batch {batch}: "
                "too few varied training pairs remain")
        slope, intercept = _line(x, y)
        for row in held:
            estimate = slope * float(row["replacement_mm"]) + intercept
            actual = float(row["original_mm"])
            converted = compare(history, estimate)["finding"] if 0 < estimate <= 25 else None
            original = compare(history, actual)["finding"]
            checked += 1
            worst = max(worst, abs(estimate - actual))
            if converted != original:
                mismatches.append(row["pair_ref"])
    if mismatches:
        raise DomainError(
            409, f"Converted readings disagree with the original bench judgment for "
            f"{len(mismatches)} held-out pairs: {', '.join(mismatches[:3])}")
    return {
        "method": "leave_one_sanitation_batch_out",
        "batches": len({row["sanitation_batch"] for row in found}),
        "pairs": len(found), "checked": checked,
        "max_abs_error_mm": round(worst, 5), "disagreements": [],
    }


def fit(conn, family, actor):
    found = pairs(conn, family)
    x = np.array([float(row["replacement_mm"]) for row in found])
    if len(found) < MIN_PAIRS or len({row["sanitation_batch"] for row in found}) < 2 \
            or np.ptp(x) < FLAT_SPAN_MM:
        raise DomainError(409, "Need 12 varied paired bench readings across two sanitation batches")
    report = _validate(rows(conn, family), found)
    y = np.array([float(row["original_mm"]) for row in found])
    slope, intercept = _line(x, y)
    existing = current(conn, family, lock=True)
    version = existing["version"] + 1 if existing else 1
    conversion = conn.execute(
        """
        INSERT INTO bench_conversions(rail_family,version,status,slope,intercept,pair_count,
                                      range_min,range_max,validation,fitted_by,toggled_by)
        VALUES (%s,%s,'enabled',%s,%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT (rail_family) DO UPDATE SET
            version=EXCLUDED.version, status='enabled', slope=EXCLUDED.slope,
            intercept=EXCLUDED.intercept, pair_count=EXCLUDED.pair_count,
            range_min=EXCLUDED.range_min, range_max=EXCLUDED.range_max,
            validation=EXCLUDED.validation, fitted_by=EXCLUDED.fitted_by, fitted_at=now(),
            toggled_by=EXCLUDED.toggled_by, toggled_at=now()
        RETURNING *
        """, (family, version, slope, intercept, len(found), float(x.min()), float(x.max()),
              Jsonb(report), actor, actor),
    ).fetchone()
    enqueue(conn, "rejudge_converted_fixture_loads",
            {"rail_family": family, "conversion_version": version})
    return conversion


def disable(conn, family, actor):
    conversion = current(conn, family, lock=True)
    if not conversion:
        raise DomainError(404, "No bench conversion fitted for this rail family")
    if conversion["status"] == "disabled":
        return conversion
    return conn.execute(
        """
        UPDATE bench_conversions SET status='disabled', toggled_by=%s, toggled_at=now()
        WHERE rail_family=%s RETURNING *
        """, (actor, family),
    ).fetchone()
