"""Sign a reusable empty kit after latest fit, sanitation, load and clip evidence."""
from core.errors import DomainError
from domain.bench_conversion import current
from domain.cage_stock import compatible, divider, position
from domain.clean_reference import fingerprint, rows
from domain.fixture_jobs import evidence
from domain.hardware_parts import verify_clips


def _converted_clearance(conn, code, panel, load, job_id):
    conversion = current(conn, panel["rail_family"], lock=True)
    if not conversion or conversion["status"] != "enabled":
        raise DomainError(409, "The bench conversion backing this reassessment is not enabled")
    rejudgment = conn.execute(
        "SELECT * FROM conversion_rejudgments WHERE measurement=%s AND conversion_version=%s",
        (load["id"], conversion["version"]),
    ).fetchone()
    if not rejudgment or rejudgment["candidate"] != code or rejudgment["job"] != job_id:
        raise DomainError(409, "Current divider load has no converted reassessment from this job")
    if rejudgment["outcome"] == "withheld":
        raise DomainError(409, "Reading falls outside the paired bench range and stays withheld")
    if rejudgment["outcome"] != "within_reference":
        raise DomainError(409, "Converted divider load did not clear the same-rail reference")
    if rejudgment["report"]["assessment"]["reference_sha256"] != fingerprint(rows(conn, panel["rail_family"])):
        raise DomainError(409, "Clean load reference cohort changed after qualification")
    return rejudgment["id"]


def release(conn, code, request, actor):
    record, wipe, load = evidence(conn, code)
    cage = position(conn, record["position"], lock=True)
    panel = divider(conn, record["divider"], lock=True)
    compatible(cage, panel)
    verify_clips(panel, request)
    if wipe["verified_by"] == actor or load["measured_by"] == actor:
        raise DomainError(409, "Independent supervisor must sign the physical reuse check")
    job = conn.execute("SELECT kind,status,result FROM jobs WHERE id=%s", (request.job_id,)).fetchone()
    rejudgment = None
    if job and job["kind"] == "rejudge_converted_fixture_loads" and job["status"] == "succeeded":
        rejudgment = _converted_clearance(conn, code, panel, load, request.job_id)
    else:
        if not job or job["kind"] != "screen_empty_cage_fixture" or job["status"] != "succeeded":
            raise DomainError(409, "A completed cleaned-fixture assessment is required")
        result = job["result"]
        if result["candidate"] != code or result["measurement"] != load["id"] \
                or result["finding"] != "within_reference":
            raise DomainError(409, "Current divider load did not clear the same-rail reference")
        if result["reference_sha256"] != fingerprint(rows(conn, panel["rail_family"])):
            raise DomainError(409, "Clean load reference cohort changed after qualification")
    return conn.execute(
        """
        INSERT INTO divider_reuse_tags(candidate,position,divider,load_id,project_job,front_clips,back_clips,bin_tag,signed_by,rejudgment)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *
        """, (code, cage["code"], panel["code"], load["id"], request.job_id,
              request.front_clips, request.back_clips, request.bin_tag, actor, rejudgment),
    ).fetchone()


def read(conn, code):
    tag = conn.execute("SELECT * FROM divider_reuse_tags WHERE candidate=%s", (code,)).fetchone()
    if not tag:
        return None
    tag["load"] = conn.execute(
        "SELECT * FROM load_measurements WHERE id=%s", (tag["load_id"],),
    ).fetchone()
    if tag["rejudgment"]:
        rejudgment = conn.execute(
            "SELECT * FROM conversion_rejudgments WHERE id=%s", (tag["rejudgment"],),
        ).fetchone()
        conversion = conn.execute(
            "SELECT status,toggled_by,toggled_at FROM bench_conversions WHERE rail_family=%s",
            (rejudgment["rail_family"],),
        ).fetchone()
        tag["conversion"] = {"rejudgment": rejudgment, "conversion_now": conversion}
    return tag
