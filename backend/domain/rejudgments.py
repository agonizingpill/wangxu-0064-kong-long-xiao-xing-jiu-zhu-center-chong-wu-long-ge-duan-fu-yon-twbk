"""Re-judge held fixture loads against the enabled bench conversion in resumable batches."""
from psycopg.types.json import Jsonb

from core.errors import DomainError
from core.jobs import enqueue
from domain.bench_conversion import current
from domain.clean_reference import rows
from domain.load_distribution import compare

BATCH = 20

PENDING = """
SELECT lm.id, lm.candidate, lm.deflection_mm
FROM load_measurements lm
JOIN divider_candidates dc ON dc.code = lm.candidate
JOIN stock_dividers sd ON sd.code = dc.divider
WHERE sd.rail_family = %s
  AND NOT EXISTS (SELECT 1 FROM load_measurements newer
                  WHERE newer.candidate = lm.candidate AND newer.id > lm.id)
  AND NOT EXISTS (SELECT 1 FROM divider_reuse_tags tag WHERE tag.candidate = lm.candidate)
  AND NOT EXISTS (SELECT 1 FROM conversion_rejudgments done
                  WHERE done.measurement = lm.id AND done.conversion_version = %s)
  AND (SELECT j.result ->> 'finding' FROM jobs j
       WHERE j.kind = 'screen_empty_cage_fixture' AND j.status = 'succeeded'
         AND j.payload ->> 'candidate' = lm.candidate
         AND (j.payload ->> 'measurement')::bigint = lm.id
       ORDER BY j.id DESC LIMIT 1) = 'hold'
"""


def submit(conn, family):
    conversion = current(conn, family)
    if not conversion or conversion["status"] != "enabled":
        raise DomainError(409, "No enabled bench conversion for this rail family")
    return enqueue(conn, "rejudge_converted_fixture_loads",
                   {"rail_family": family, "conversion_version": conversion["version"]})


def rejudge(conn, family, version, job_id):
    conversion = current(conn, family)
    if not conversion or conversion["status"] != "enabled" or conversion["version"] != version:
        raise DomainError(409, "Bench conversion is no longer enabled at this version")
    pending = conn.execute(
        PENDING + " ORDER BY lm.id LIMIT %s", (family, version, BATCH + 1),
    ).fetchall()
    history = rows(conn, family)
    judged = 0
    for measurement in pending[:BATCH]:
        raw = float(measurement["deflection_mm"])
        report = {
            "method": "paired_bench_conversion", "rail_family": family,
            "conversion_version": version, "slope": conversion["slope"],
            "intercept": conversion["intercept"], "pair_count": conversion["pair_count"],
            "paired_range_mm": [float(conversion["range_min"]), float(conversion["range_max"])],
            "raw_mm": raw,
        }
        if raw < float(conversion["range_min"]) or raw > float(conversion["range_max"]):
            outcome, converted = "withheld", None
            report["reason"] = "outside_paired_range"
        else:
            converted = float(conversion["slope"]) * raw + float(conversion["intercept"])
            report["converted_mm"] = round(converted, 5)
            report["assessment"] = compare(history, converted)
            outcome = report["assessment"]["finding"]
        written = conn.execute(
            """
            INSERT INTO conversion_rejudgments(candidate,measurement,rail_family,conversion_version,
                                               job,raw_mm,converted_mm,outcome,report)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (measurement,conversion_version) DO NOTHING RETURNING id
            """, (measurement["candidate"], measurement["id"], family, version, job_id,
                  raw, converted, outcome, Jsonb(report)),
        ).fetchone()
        judged += 1 if written else 0
    remaining = conn.execute(
        f"SELECT count(*) AS n FROM ({PENDING}) rest", (family, version),
    ).fetchone()["n"]
    if remaining:
        enqueue(conn, "rejudge_converted_fixture_loads",
                {"rail_family": family, "conversion_version": version})
    return {"rail_family": family, "conversion_version": version,
            "judged": judged, "remaining": remaining}


def latest_for(conn, code):
    return conn.execute(
        """
        SELECT r.* FROM conversion_rejudgments r
        JOIN load_measurements lm ON lm.id = r.measurement
        WHERE r.candidate = %s
        ORDER BY lm.id DESC, r.conversion_version DESC LIMIT 1
        """, (code,),
    ).fetchone()
