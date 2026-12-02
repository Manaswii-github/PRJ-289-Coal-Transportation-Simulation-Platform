
from typing import Optional, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import text

from app.database.connection import get_engine
from app.api.replay import get_simulation_state


router = APIRouter(
    prefix="/alerts",
    tags=["alerts"]
)


class GenerateAlertRequest(BaseModel):

    timestamp: str


@router.get("")
def get_alerts(
    severity: Optional[str] = None,
    status: Optional[str] = None,
    movement_type: Optional[str] = None,
    search: Optional[str] = None,
    timestamp: Optional[str] = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0)
):

    conditions = ["1 = 1"]

    params = {}

    if severity and severity != "ALL":

        conditions.append(
            "severity = :severity"
        )

        params["severity"] = severity

    if status and status != "ALL":

        conditions.append(
            "status = :status"
        )

        params["status"] = status

    if movement_type and movement_type != "ALL":

        conditions.append(
            "movement_type = :movement_type"
        )

        params["movement_type"] = movement_type

    if timestamp:

        conditions.append(
            "event_timestamp <= :timestamp"
        )

        params["timestamp"] = timestamp.replace(
            "T", " "
        )

    if search:

        conditions.append(
            """
            (
                movement_code LIKE :search
                OR title LIKE :search
                OR message LIKE :search
            )
            """
        )

        params["search"] = f"%{search}%"

    where_clause = " AND ".join(conditions)

    count_sql = text(
        f"""
        SELECT COUNT(*)
        FROM sim_alerts
        WHERE {where_clause}
        """
    )

    sql = text(
        f"""
        SELECT *
        FROM sim_alerts
        WHERE {where_clause}
        ORDER BY
            FIELD(
                severity,
                'CRITICAL',
                'HIGH',
                'WARNING',
                'INFO',
                'SUCCESS'
            ),
            event_timestamp DESC,
            alert_id DESC
        LIMIT :limit OFFSET :offset
        """
    )

    with get_engine().connect() as connection:

        total = connection.execute(
            count_sql,
            params
        ).scalar()

        rows = connection.execute(
            sql,
            {
                **params,
                "limit": limit,
                "offset": offset
            }
        ).mappings().all()

    return {
        "total": int(total or 0),
        "limit": limit,
        "offset": offset,
        "alerts": [
            dict(row) for row in rows
        ]
    }


@router.get("/summary")
def get_alert_summary(
    timestamp: Optional[str] = None
):

    condition = ""

    params = {}

    if timestamp:

        condition = """
            WHERE event_timestamp <= :timestamp
        """

        params["timestamp"] = timestamp.replace(
            "T", " "
        )

    sql = text(
        f"""
        SELECT
            COUNT(*) AS total,

            SUM(
                CASE WHEN severity = 'CRITICAL'
                THEN 1 ELSE 0 END
            ) AS critical,

            SUM(
                CASE WHEN severity = 'HIGH'
                THEN 1 ELSE 0 END
            ) AS high,

            SUM(
                CASE WHEN severity = 'WARNING'
                THEN 1 ELSE 0 END
            ) AS warning,

            SUM(
                CASE WHEN severity = 'INFO'
                THEN 1 ELSE 0 END
            ) AS info,

            SUM(
                CASE WHEN severity = 'SUCCESS'
                THEN 1 ELSE 0 END
            ) AS success,

            SUM(
                CASE WHEN status = 'OPEN'
                THEN 1 ELSE 0 END
            ) AS open,

            SUM(
                CASE WHEN status = 'ACKNOWLEDGED'
                THEN 1 ELSE 0 END
            ) AS acknowledged,

            SUM(
                CASE WHEN status = 'RESOLVED'
                THEN 1 ELSE 0 END
            ) AS resolved

        FROM sim_alerts

        {condition}
        """
    )

    with get_engine().connect() as connection:

        row = connection.execute(
            sql,
            params
        ).mappings().first()

    return {
        key: int(value or 0)
        for key, value in row.items()
    }


@router.post("/generate")
def generate_simulation_alerts(
    request: GenerateAlertRequest
):

    state = get_simulation_state(
        request.timestamp
    )

    if state.get("alert_generation_status") != "SUCCESS":

        raise HTTPException(
            status_code=500,
            detail="Failed to generate simulation alerts"
        )

    return {
        "message": "Alert evaluation completed",
        "simulation_time": state["simulation_time"],
        "evaluated_alerts": state.get(
            "evaluated_alerts",
            0
        ),
        "movement_count": state.get(
            "movement_count",
            0
        ),
        "alert_generation_status": "SUCCESS"
    }


@router.patch("/{alert_id}/{action}")
def update_alert_status(
    alert_id: int,
    action: Literal[
        "acknowledge",
        "resolve",
        "reopen"
    ]
):

    updates = {

        "acknowledge": """
            status = 'ACKNOWLEDGED',
            acknowledged_at = COALESCE(
                acknowledged_at, NOW()
            ),
            resolved_at = NULL
        """,

        "resolve": """
            status = 'RESOLVED',
            resolved_at = COALESCE(
                resolved_at, NOW()
            )
        """,

        "reopen": """
            status = 'OPEN',
            acknowledged_at = NULL,
            resolved_at = NULL
        """
    }

    sql = text(
        f"""
        UPDATE sim_alerts
        SET {updates[action]}
        WHERE alert_id = :alert_id
        """
    )

    with get_engine().begin() as connection:

        existing = connection.execute(
            text(
                """
                SELECT alert_id
                FROM sim_alerts
                WHERE alert_id = :alert_id
                """
            ),
            {
                "alert_id": alert_id
            }
        ).first()

        if not existing:

            raise HTTPException(
                status_code=404,
                detail="Alert not found"
            )

        connection.execute(
            sql,
            {
                "alert_id": alert_id
            }
        )

        updated_alert = connection.execute(
            text(
                """
                SELECT *
                FROM sim_alerts
                WHERE alert_id = :alert_id
                """
            ),
            {
                "alert_id": alert_id
            }
        ).mappings().first()

    return {
        "message": "Alert updated successfully",
        "alert_id": alert_id,
        "action": action,
        "alert": dict(updated_alert)
    }
