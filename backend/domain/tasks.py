"""Dispatch Box-Cox deflection assessments and converted re-judgment batches."""
from core.errors import DomainError
from domain.fixture_jobs import evaluate
from domain.rejudgments import rejudge


def run(conn, job_id, kind, payload):
    if kind == "screen_empty_cage_fixture":
        return evaluate(conn, payload["candidate"], payload["measurement"])
    if kind == "rejudge_converted_fixture_loads":
        return rejudge(conn, payload["rail_family"], payload["conversion_version"], job_id)
    raise DomainError(422, "Unknown empty-cage reuse task")
