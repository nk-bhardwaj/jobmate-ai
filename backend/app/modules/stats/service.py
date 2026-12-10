"""Single-query aggregation of a user's counters.

Relevance thresholds mirror the frontend-facing 0-100 scale: a match is
"relevant" at >= 70 and "high relevance" at >= 90 (scores are stored 0-1).
"""

from __future__ import annotations

from app.core.database import get_db_connection

_RELEVANT_FLOOR = 0.7
_HIGH_FLOOR = 0.9

_STATS_SQL = """
WITH
resume_stats AS (
    SELECT
        COUNT(*)                                                            AS total,
        COUNT(*) FILTER (WHERE parse_status = 'COMPLETED')                 AS analyzed,
        COUNT(*) FILTER (WHERE parse_status = 'PENDING')                   AS pending,
        COUNT(*) FILTER (WHERE parse_status = 'PROCESSING')                AS processing,
        COUNT(*) FILTER (WHERE parse_status = 'FAILED')                    AS failed
    FROM resumes
    WHERE user_id = %s
),
run_stats AS (
    SELECT
        COUNT(*)                                                            AS total_runs,
        COUNT(*) FILTER (WHERE status = 'COMPLETED')                       AS completed_runs,
        COUNT(*) FILTER (WHERE status = 'FAILED')                          AS failed_runs,
        COUNT(*) FILTER (WHERE status IN ('PENDING', 'PROCESSING'))        AS active_runs,
        COALESCE(SUM(jobs_found), 0)                                       AS jobs_discovered,
        MAX(created_at)                                                    AS last_run_at
    FROM job_discovery_runs
    WHERE user_id = %s
),
match_stats AS (
    SELECT
        COUNT(*)                                                            AS total,
        COUNT(*) FILTER (WHERE relevance_score >= %s)                      AS relevant,
        COUNT(*) FILTER (WHERE relevance_score >= %s)                      AS high_relevance,
        AVG(relevance_score)                                               AS average_score,
        MAX(relevance_score)                                               AS top_score,
        MAX(created_at)                                                    AS last_matched_at
    FROM job_matches
    WHERE user_id = %s
),
application_stats AS (
    SELECT
        COUNT(*)                                                            AS total,
        COUNT(*) FILTER (WHERE status = 'SAVED')                            AS saved,
        COUNT(*) FILTER (WHERE status = 'APPLIED')                          AS applied,
        COUNT(*) FILTER (WHERE status = 'INTERVIEW')                        AS interview,
        COUNT(*) FILTER (WHERE status = 'REJECTED')                         AS rejected,
        COUNT(*) FILTER (WHERE status = 'OFFER')                            AS offer
    FROM applications
    WHERE user_id = %s
)
SELECT
    u.created_at,
    rs.total, rs.analyzed, rs.pending, rs.processing, rs.failed,
    rn.total_runs, rn.completed_runs, rn.failed_runs, rn.active_runs,
    rn.jobs_discovered, rn.last_run_at,
    ms.total, ms.relevant, ms.high_relevance,
    ms.average_score, ms.top_score, ms.last_matched_at,
    ap.total, ap.saved, ap.applied, ap.interview, ap.rejected, ap.offer
FROM users u
LEFT JOIN resume_stats rs ON TRUE
LEFT JOIN run_stats rn ON TRUE
LEFT JOIN match_stats ms ON TRUE
LEFT JOIN application_stats ap ON TRUE
WHERE u.id = %s
"""


def _score(value) -> int | None:
    return None if value is None else round(float(value) * 100)


class StatsService:
    """Aggregate counts for one user; every query is filtered by ``user_id``."""

    def get_user_stats(self, user_id: str) -> dict:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                _STATS_SQL,
                (user_id, user_id, _RELEVANT_FLOOR, _HIGH_FLOOR, user_id, user_id, user_id),
            )
            row = cur.fetchone()

        if row is None:
            raise ValueError("User not found")

        return {
            "user_id": user_id,
            "member_since": row[0],
            "resumes": {
                "total": int(row[1]),
                "analyzed": int(row[2]),
                "pending": int(row[3]),
                "processing": int(row[4]),
                "failed": int(row[5]),
            },
            "discovery": {
                "total_runs": int(row[6]),
                "completed_runs": int(row[7]),
                "failed_runs": int(row[8]),
                "active_runs": int(row[9]),
                "jobs_discovered": int(row[10]),
                "last_run_at": row[11],
            },
            "matches": {
                "total": int(row[12]),
                "relevant": int(row[13]),
                "high_relevance": int(row[14]),
                "average_score": _score(row[15]),
                "top_score": _score(row[16]),
                "last_matched_at": row[17],
            },
            "applications": {
                "total": int(row[18]),
                "saved": int(row[19]),
                "applied": int(row[20]),
                "interview": int(row[21]),
                "rejected": int(row[22]),
                "offer": int(row[23]),
            },
        }


stats_service = StatsService()
