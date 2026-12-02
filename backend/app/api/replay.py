
import logging

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database.connection import get_engine
from app.ml.eta_model import get_eta_predictor
from app.services.alert_service import generate_alerts


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/simulation",
    tags=["simulation-replay"],
)


def _parse_timestamp(value: str) -> datetime:

    value = value.strip().replace("Z", "")

    try:

        timestamp = datetime.fromisoformat(value)

        if timestamp.tzinfo is not None:
            timestamp = timestamp.replace(tzinfo=None)

        return timestamp

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=(
                "timestamp must be ISO format, "
                "for example 2026-09-20T06:00:00"
            ),
        ) from exc


def _float(value):

    if value is None:
        return None

    return float(value)


def _iso(value):

    if value is None:
        return None

    return value.isoformat()


def _load_movements(
    sim_time: Optional[datetime] = None,
    movement_code: Optional[str] = None,
):

    rail_conditions = []
    truck_conditions = []

    params = {}

    if sim_time is not None:

        day_start = sim_time.replace(
            hour=0,
            minute=0,
            second=0,
            microsecond=0,
        )

        day_end = day_start + timedelta(days=1)

        params["day_start"] = day_start
        params["day_end"] = day_end
        params["sim_time"] = sim_time

        rail_conditions.extend([
            "m.scheduled_departure < :day_end",
            "m.actual_arrival >= :day_start",
        ])

        truck_conditions.extend([
            "m.scheduled_departure < :day_end",
            "m.actual_arrival >= :day_start",
        ])

    if movement_code is not None:

        params["movement_code"] = movement_code

        rail_conditions.append(
            "m.movement_code = :movement_code"
        )

        truck_conditions.append(
            "m.truck_code = :movement_code"
        )

    rail_where = (
        "WHERE " + " AND ".join(rail_conditions)
        if rail_conditions
        else ""
    )

    truck_where = (
        "WHERE " + " AND ".join(truck_conditions)
        if truck_conditions
        else ""
    )

    rail_sql = text(
        f"""
        SELECT
            'RAIL' AS movement_type,
            m.movement_code,
            m.rake_id AS vehicle_id,
            m.rail_id AS internal_id,
            m.route_id,
            m.source_name,
            m.destination_name,
            m.coal_grade,
            m.wagon_count,
            m.tonnage,
            m.scheduled_departure,
            m.actual_arrival,
            m.status,
            m.previous_delay_min AS master_delay_min

        FROM sim_rail_movements m

        {rail_where}
        """
    )

    truck_sql = text(
        f"""
        SELECT
            'ROAD' AS movement_type,
            m.truck_code AS movement_code,
            m.shipment_code AS vehicle_id,
            m.truck_id AS internal_id,
            m.route_id,
            m.source_name,
            m.destination_name,
            m.coal_grade,
            NULL AS wagon_count,
            m.load_t AS tonnage,
            m.scheduled_departure,
            m.actual_arrival,
            m.status,
            m.previous_delay_min AS master_delay_min

        FROM sim_trucks m

        {truck_where}
        """
    )

    route_sql = text(
        """
        SELECT
            route_id,
            distance_km,
            source_lat,
            source_lon,
            destination_lat,
            destination_lon

        FROM sim_routes
        """
    )

    rail_telemetry_conditions = list(
        rail_conditions
    )

    truck_telemetry_conditions = list(
        truck_conditions
    )

    if sim_time is not None:

        rail_telemetry_conditions.append(
            "t.recorded_at <= :sim_time"
        )

        truck_telemetry_conditions.append(
            "t.recorded_at <= :sim_time"
        )

    rail_telemetry_conditions.extend([
        "t.recorded_at >= m.scheduled_departure",
        "t.recorded_at <= m.actual_arrival",
    ])

    truck_telemetry_conditions.extend([
        "t.recorded_at >= m.scheduled_departure",
        "t.recorded_at <= m.actual_arrival",
    ])

    rail_telemetry_where = (
        "WHERE "
        + " AND ".join(rail_telemetry_conditions)
    )

    truck_telemetry_where = (
        "WHERE "
        + " AND ".join(truck_telemetry_conditions)
    )

    rail_telemetry_sql = text(
        f"""
        SELECT
            t.rail_id,
            t.recorded_at,
            t.latitude,
            t.longitude,
            t.speed_kmph,
            t.distance_travelled_km,
            t.distance_remaining_km,
            t.segment_name,
            t.delay_min,
            t.weather_code,
            NULL AS traffic_level

        FROM sim_rail_telemetry t

        INNER JOIN sim_rail_movements m
            ON m.rail_id = t.rail_id

        {rail_telemetry_where}

        ORDER BY
            t.rail_id,
            t.recorded_at
        """
    )

    truck_telemetry_sql = text(
        f"""
        SELECT
            t.truck_id,
            t.recorded_at,
            t.latitude,
            t.longitude,
            t.speed_kmph,
            t.distance_travelled_km,
            t.distance_remaining_km,
            t.road_segment AS segment_name,
            t.delay_min,
            t.weather_code,
            t.traffic_level

        FROM sim_truck_telemetry t

        INNER JOIN sim_trucks m
            ON m.truck_id = t.truck_id

        {truck_telemetry_where}

        ORDER BY
            t.truck_id,
            t.recorded_at
        """
    )

    with get_engine().connect() as connection:

        rails = (
            connection.execute(
                rail_sql,
                params,
            )
            .mappings()
            .all()
        )

        trucks = (
            connection.execute(
                truck_sql,
                params,
            )
            .mappings()
            .all()
        )

        routes = (
            connection.execute(
                route_sql
            )
            .mappings()
            .all()
        )

        rail_telemetry = (
            connection.execute(
                rail_telemetry_sql,
                params,
            )
            .mappings()
            .all()
        )

        truck_telemetry = (
            connection.execute(
                truck_telemetry_sql,
                params,
            )
            .mappings()
            .all()
        )

    route_map = {
        int(row["route_id"]): row
        for row in routes
    }

    rail_telemetry_map = {}

    for row in rail_telemetry:

        rail_telemetry_map.setdefault(
            int(row["rail_id"]),
            [],
        ).append(row)

    truck_telemetry_map = {}

    for row in truck_telemetry:

        truck_telemetry_map.setdefault(
            int(row["truck_id"]),
            [],
        ).append(row)

    return (
        list(rails) + list(trucks),
        route_map,
        rail_telemetry_map,
        truck_telemetry_map,
    )


def _nearest_telemetry(
    rows,
    sim_time: datetime,
):

    eligible = [
        row
        for row in rows
        if row["recorded_at"] <= sim_time
    ]

    return max(
        eligible,
        key=lambda row: row["recorded_at"],
        default=None,
    )


def _stationary_duration(
    rows,
    sim_time: datetime,
    departure: datetime,
):

    eligible = sorted(
        [
            row
            for row in rows
            if departure < row["recorded_at"] <= sim_time
        ],
        key=lambda row: row["recorded_at"],
        reverse=True,
    )

    if len(eligible) < 2:
        return 0.0

    latest = eligible[0]

    if float(latest["speed_kmph"] or 0) > 0:
        return 0.0

    latest_distance = float(
        latest["distance_travelled_km"] or 0
    )

    stationary_since = latest["recorded_at"]

    for row in eligible[1:]:

        speed = float(
            row["speed_kmph"] or 0
        )

        travelled = float(
            row["distance_travelled_km"] or 0
        )

        if speed > 0:
            break

        if abs(travelled - latest_distance) > 0.05:
            break

        stationary_since = row["recorded_at"]

    duration = (
        latest["recorded_at"] - stationary_since
    ).total_seconds() / 60

    return max(
        0.0,
        duration,
    )


def _movement_row(
    row,
    sim_time: datetime,
    route,
    telemetry,
    telemetry_rows=None,
):

    telemetry_rows = telemetry_rows or []

    source_lat = float(
        route["source_lat"]
    )

    source_lon = float(
        route["source_lon"]
    )

    destination_lat = float(
        route["destination_lat"]
    )

    destination_lon = float(
        route["destination_lon"]
    )

    departure = row["scheduled_departure"]

    arrival = row["actual_arrival"]

    distance = float(
        route["distance_km"]
    )

    traffic_level = None
    weather_code = None
    stationary_minutes = 0.0

    if telemetry is not None:

        latitude = float(
            telemetry["latitude"]
        )

        longitude = float(
            telemetry["longitude"]
        )

        speed = float(
            telemetry["speed_kmph"]
        )

        travelled = float(
            telemetry["distance_travelled_km"]
        )

        remaining = float(
            telemetry["distance_remaining_km"]
        )

        delay_min = float(
            telemetry["delay_min"] or 0
        )

        telemetry_time = telemetry["recorded_at"]

        segment = telemetry["segment_name"]

        traffic_level = telemetry.get(
            "traffic_level"
        )

        weather_code = telemetry.get(
            "weather_code"
        )

    else:

        latitude = source_lat

        longitude = source_lon

        speed = 0.0

        travelled = 0.0

        remaining = distance

        delay_min = 0.0

        telemetry_time = None

        segment = "NO_TELEMETRY"

    if departure <= sim_time < arrival:

        stationary_minutes = _stationary_duration(
            telemetry_rows,
            sim_time,
            departure,
        )

    if sim_time < departure:

        replay_status = "PLANNED"

        latitude = source_lat
        longitude = source_lon

        speed = 0.0
        travelled = 0.0
        remaining = distance
        delay_min = 0.0

        telemetry_time = None

        traffic_level = None
        weather_code = None
        stationary_minutes = 0.0

        segment = "NOT_DEPARTED"

    elif sim_time >= arrival:

        replay_status = (
            "DELIVERED"
            if row["movement_type"] == "ROAD"
            else "ARRIVED"
        )

        latitude = destination_lat
        longitude = destination_lon

        speed = 0.0
        travelled = distance
        remaining = 0.0

        stationary_minutes = 0.0

    elif stationary_minutes >= 20:

        replay_status = "STOPPED"

    elif delay_min > 0:

        replay_status = "DELAYED"

    else:

        replay_status = "IN_TRANSIT"

    progress = (
        travelled / distance
        if distance > 0
        else 0.0
    )

    progress = max(
        0.0,
        min(1.0, progress),
    )

    predicted_delay_min = None

    predicted_eta = None

    is_active = (
        departure <= sim_time < arrival
        and remaining > 0
    )

    if is_active:

        try:

            predictor = get_eta_predictor()

            average_speed = (
                speed
                if speed > 0
                else distance / max(
                    (
                        arrival - departure
                    ).total_seconds() / 3600,
                    1 / 60,
                )
            )

            prediction = predictor.predict(

                distance_remaining_km=max(
                    0.0,
                    remaining,
                ),

                current_speed_kmph=max(
                    0.0,
                    speed,
                ),

                average_speed_kmph=max(
                    0.0,
                    average_speed,
                ),

                previous_delay_min=max(
                    0.0,
                    delay_min,
                ),

                dwell_time_min=stationary_minutes,

                temperature_c=25.0,

                humidity_pct=60.0,

                rain_mm=0.0,

                wind_speed_kmph=0.0,

                traffic_level=(
                    traffic_level or "NONE"
                ),

                hour_of_day=sim_time.hour,

                day_of_week=sim_time.weekday(),

            )

            predicted_delay_min = prediction.get(
                "predicted_delay_minutes"
            )

            if predicted_delay_min is not None:

                predicted_delay_min = float(
                    predicted_delay_min
                )

            travel_minutes = prediction.get(
                "predicted_travel_minutes"
            )

            if travel_minutes is not None:

                predicted_eta = (
                    sim_time
                    + timedelta(
                        minutes=float(travel_minutes)
                    )
                ).isoformat()

        except (
            FileNotFoundError,
            ValueError,
            TypeError,
            KeyError,
        ) as exc:

            logger.warning(
                "ML prediction unavailable for %s: %s",
                row["movement_code"],
                exc,
            )

    return {

        "movement_type": row["movement_type"],

        "movement_code": row["movement_code"],

        "vehicle_id": row["vehicle_id"],

        "route_id": row["route_id"],

        "source_name": row["source_name"],

        "destination_name": row["destination_name"],

        "source_lat": source_lat,

        "source_lon": source_lon,

        "destination_lat": destination_lat,

        "destination_lon": destination_lon,

        "coal_grade": row["coal_grade"],

        "wagon_count": row["wagon_count"],

        "tonnage": _float(
            row["tonnage"]
        ),

        "scheduled_departure": _iso(
            departure
        ),

        "actual_arrival": _iso(
            arrival
        ),

        "requested_timestamp": sim_time.isoformat(),

        "telemetry_time": _iso(
            telemetry_time
        ),

        "nearest_telemetry_timestamp": _iso(
            telemetry_time
        ),

        "latitude": latitude,

        "longitude": longitude,

        "speed_kmph": speed,

        "distance_travelled_km": travelled,

        "distance_remaining_km": remaining,

        "replay_status": replay_status,

        "delay_min": delay_min,

        "previous_delay_min": delay_min,

        "predicted_delay_min": predicted_delay_min,

        "predicted_eta": predicted_eta,

        "traffic_level": traffic_level,

        "weather_code": weather_code,

        "stationary_minutes": round(
            stationary_minutes,
            2,
        ),

        "progress": progress,

        "segment": segment,

        "source": "SIMULATION_REPLAY_LATEST_TELEMETRY",

    }


@router.get("/state")
def get_simulation_state(
    timestamp: str = Query(
        ...,
        description="Simulation timestamp",
    ),
) -> Dict[str, Any]:

    sim_time = _parse_timestamp(
        timestamp
    )

    (
        movements,
        route_map,
        rail_telemetry_map,
        truck_telemetry_map,
    ) = _load_movements(
        sim_time=sim_time
    )

    selected_date = sim_time.date()

    trains: List[Dict[str, Any]] = []

    trucks: List[Dict[str, Any]] = []

    for row in movements:

        departure = row["scheduled_departure"]

        arrival = row["actual_arrival"]

        if not (
            departure.date()
            <= selected_date
            <= arrival.date()
        ):
            continue

        route = route_map.get(
            int(row["route_id"])
        )

        if route is None:
            continue

        if row["movement_type"] == "RAIL":

            telemetry_rows = rail_telemetry_map.get(
                int(row["internal_id"]),
                [],
            )

        else:

            telemetry_rows = truck_telemetry_map.get(
                int(row["internal_id"]),
                [],
            )

        telemetry = _nearest_telemetry(
            telemetry_rows,
            sim_time,
        )

        item = _movement_row(
            row,
            sim_time,
            route,
            telemetry,
            telemetry_rows,
        )

        if row["movement_type"] == "RAIL":

            trains.append(item)

        else:

            trucks.append(item)

    trains.sort(
        key=lambda item: item["movement_code"]
    )

    trucks.sort(
        key=lambda item: item["movement_code"]
    )

    all_movements = trains + trucks

    evaluated_alerts = 0

    alert_generation_status = "SUCCESS"

    try:

        evaluated_alerts = generate_alerts(
            all_movements,
            sim_time,
        )

    except SQLAlchemyError:

        alert_generation_status = "FAILED"

        logger.exception(
            "Failed to generate simulation alerts"
        )

    telemetry_timestamps = [

        datetime.fromisoformat(
            movement["telemetry_time"]
        )

        for movement in all_movements

        if movement.get("telemetry_time")

    ]

    latest_telemetry_timestamp = max(
        telemetry_timestamps,
        default=None,
    )

    return {

        "simulation_time": sim_time.isoformat(),

        "requested_timestamp": sim_time.isoformat(),

        "nearest_telemetry_timestamp": _iso(
            latest_telemetry_timestamp
        ),

        "mode": "HISTORICAL_REPLAY",

        "movement_count": len(
            all_movements
        ),

        "evaluated_alerts": evaluated_alerts,

        "alert_generation_status": alert_generation_status,

        "trains": trains,

        "trucks": trucks,

        "movements": all_movements,

    }


@router.get("/routes/{route_id}")
def get_simulation_route(
    route_id: int,
) -> Dict[str, Any]:

    sql = text(
        """
        SELECT
            route_id,
            point_sequence,
            latitude,
            longitude

        FROM sim_route_points

        WHERE route_id = :route_id

        ORDER BY point_sequence
        """
    )

    with get_engine().connect() as connection:

        rows = (
            connection.execute(
                sql,
                {
                    "route_id": route_id
                },
            )
            .mappings()
            .all()
        )

    points = [

        [
            float(row["latitude"]),
            float(row["longitude"]),
        ]

        for row in rows

    ]

    return {

        "route_id": route_id,

        "points": points,

    }


@router.get("/movement/{movement_code}")
def get_simulation_movement(
    movement_code: str,
) -> Dict[str, Any]:

    code = movement_code.strip().upper()

    (
        movements,
        route_map,
        rail_telemetry_map,
        truck_telemetry_map,
    ) = _load_movements(
        movement_code=code
    )

    row = next(
        (
            item
            for item in movements
            if str(
                item["movement_code"]
            ).upper() == code
        ),
        None,
    )

    if row is None:

        raise HTTPException(
            status_code=404,
            detail=f"Movement {code} not found",
        )

    route = route_map.get(
        int(row["route_id"])
    )

    if route is None:

        raise HTTPException(
            status_code=404,
            detail=f"Route for {code} not found",
        )

    telemetry_map = (
        rail_telemetry_map
        if row["movement_type"] == "RAIL"
        else truck_telemetry_map
    )

    telemetry_rows = telemetry_map.get(
        int(row["internal_id"]),
        [],
    )

    telemetry = _nearest_telemetry(
        telemetry_rows,
        row["scheduled_departure"],
    )

    return _movement_row(
        row,
        row["scheduled_departure"],
        route,
        telemetry,
        telemetry_rows,
    )


@router.get("/range")
def get_simulation_range() -> Dict[str, Optional[str]]:

    sql = text(
        """
        SELECT
            MIN(start_time) AS min_time,
            MAX(end_time) AS max_time

        FROM (

            SELECT
                MIN(scheduled_departure) AS start_time,
                MAX(actual_arrival) AS end_time

            FROM sim_rail_movements

            UNION ALL

            SELECT
                MIN(scheduled_departure) AS start_time,
                MAX(actual_arrival) AS end_time

            FROM sim_trucks

        ) x
        """
    )

    with get_engine().connect() as connection:

        row = (
            connection.execute(sql)
            .mappings()
            .first()
        )

    return {

        "min_time": _iso(
            row["min_time"]
            if row
            else None
        ),

        "max_time": _iso(
            row["max_time"]
            if row
            else None
        ),

    }
