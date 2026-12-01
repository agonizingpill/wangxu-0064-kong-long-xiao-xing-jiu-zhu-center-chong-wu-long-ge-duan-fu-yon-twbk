"""Store paired deflections taken by the repaired and the replacement bench on one divider."""


def add(conn, body, actor):
    return conn.execute(
        """
        INSERT INTO bench_pair_readings(pair_ref,rail_family,divider_ref,sanitation_batch,original_mm,replacement_mm,recorded_by)
        VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *
        """, (body.pair_ref, body.rail_family, body.divider_ref, body.sanitation_batch,
              body.original_mm, body.replacement_mm, actor),
    ).fetchone()


def pairs(conn, family):
    return conn.execute(
        "SELECT * FROM bench_pair_readings WHERE rail_family=%s ORDER BY pair_ref LIMIT 500", (family,),
    ).fetchall()
