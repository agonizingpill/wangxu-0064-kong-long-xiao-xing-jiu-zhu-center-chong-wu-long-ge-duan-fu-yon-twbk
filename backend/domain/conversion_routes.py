"""Pair the repaired and replacement benches, validate the conversion and re-judge held loads."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import bench_conversion, bench_pairs, rejudgments
from domain.contracts import PairInput, RailFamily

router = APIRouter(tags=["台架配对换算和待定重判"])


@router.post("/bench-pair-readings", status_code=201)
def pair(body: PairInput, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return bench_pairs.add(conn, body, actor["username"])


@router.get("/bench-pair-readings/{family}")
def paired(family: RailFamily, _actor=Depends(allow())):
    with transaction() as conn:
        return {"pairs": bench_pairs.pairs(conn, family)}


@router.get("/bench-conversions/{family}")
def conversion(family: RailFamily, _actor=Depends(allow())):
    with transaction() as conn:
        return {"conversion": bench_conversion.current(conn, family)}


@router.post("/bench-conversions/{family}/fit")
def fit(family: RailFamily, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return bench_conversion.fit(conn, family, actor["username"])


@router.post("/bench-conversions/{family}/disable")
def disable(family: RailFamily, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return bench_conversion.disable(conn, family, actor["username"])


@router.post("/bench-conversions/{family}/rejudge", status_code=202)
def rejudge(family: RailFamily, _actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return rejudgments.submit(conn, family)
