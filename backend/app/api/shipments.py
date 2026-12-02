
from datetime import datetime, timedelta
from typing import Literal, Optional
from uuid import uuid4
from math import ceil
from random import randint

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.database.connection import get_engine


router = APIRouter(
    prefix="/shipments",
    tags=["Shipments"]
)


class ConsignmentCreate(BaseModel):
    movement_type: Literal["ROAD", "RAIL"]
    route_id: int = Field(gt=0)
    coal_grade: str = Field(min_length=1, max_length=30)
    scheduled_departure: datetime

    capacity_t: Optional[float] = Field(default=None, gt=0)
    load_t: Optional[float] = Field(default=None, gt=0)

    wagon_count: Optional[int] = Field(default=None, gt=0)
    payload_per_wagon_t: Optional[float] = Field(
        default=None, gt=0
    )


@router.get("/routes")
def get_routes():

    query = text("""
        SELECT
            route_id,
            route_code,
            movement_type,
            source_name,
            destination_name,
            distance_km
        FROM sim_routes
        ORDER BY movement_type, source_name, destination_name
    """)

    with get_engine().connect() as conn:
        rows = conn.execute(query).mappings().all()

    return [dict(row) for row in rows]


@router.get("")
def get_shipments():

    query = text("""
        SELECT
            truck_code AS movement_code,
            shipment_code AS consignment_code,
            'ROAD' AS movement_type,
            source_name,
            destination_name,
            coal_grade,
            load_t AS tonnage,
            scheduled_departure,
            scheduled_arrival,
            status,
            created_at
        FROM sim_trucks

        UNION ALL

        SELECT
            movement_code,
            rake_id AS consignment_code,
            'RAIL' AS movement_type,
            source_name,
            destination_name,
            coal_grade,
            tonnage,
            scheduled_departure,
            scheduled_arrival,
            status,
            created_at
        FROM sim_rail_movements

        ORDER BY created_at DESC, scheduled_departure DESC
    """)

    with get_engine().connect() as conn:
        rows = conn.execute(query).mappings().all()

    return [dict(row) for row in rows]


@router.post("", status_code=201)
def create_consignment(data: ConsignmentCreate):

    if data.scheduled_departure.tzinfo is not None:
        raise HTTPException(
            400,
            "Use a local departure date and time without timezone."
        )

    if data.movement_type == "ROAD":

        if data.capacity_t is None or data.load_t is None:
            raise HTTPException(
                400,
                "Truck capacity and load are required."
            )

        if data.load_t > data.capacity_t:
            raise HTTPException(
                400,
                "Coal load cannot exceed truck capacity."
            )

    else:

        if (
            data.wagon_count is None
            or data.payload_per_wagon_t is None
        ):
            raise HTTPException(
                400,
                "Wagon count and payload are required."
            )

    with get_engine().begin() as conn:

        route = conn.execute(
            text("""
                SELECT *
                FROM sim_routes
                WHERE route_id = :route_id
                  AND movement_type = :movement_type
            """),
            {
                "route_id": data.route_id,
                "movement_type": data.movement_type
            }
        ).mappings().first()

        if route is None:
            raise HTTPException(404, "Invalid route selected.")

        points = conn.execute(
            text("""
                SELECT latitude, longitude
                FROM sim_route_points
                WHERE route_id = :route_id
                ORDER BY point_sequence
            """),
            {"route_id": data.route_id}
        ).mappings().all()

        if len(points) < 2:
            raise HTTPException(
                400,
                "Selected route has insufficient map coordinates."
            )

        unique_id = uuid4().hex[:16].upper()

        distance = float(route["distance_km"])

        if distance <= 0:
            raise HTTPException(400, "Invalid route distance.")

        average_speed = (
            42 if data.movement_type == "ROAD" else 50
        )

        travel_hours = ceil(distance / average_speed)

        scheduled_arrival = (
            data.scheduled_departure
            + timedelta(hours=travel_hours)
        )

        simulated_delay = randint(0, 90)

        actual_arrival = (
            scheduled_arrival
            + timedelta(minutes=simulated_delay)
        )

        params = {
            "route_id": data.route_id,
            "source": route["source_name"],
            "destination": route["destination_name"],
            "coal_grade": data.coal_grade,
            "departure": data.scheduled_departure,
            "scheduled_arrival": scheduled_arrival,
            "actual_arrival": actual_arrival,
            "latitude": route["source_lat"],
            "longitude": route["source_lon"],
            "distance": distance,
            "created_at": datetime.now()
        }

        if data.movement_type == "ROAD":

            movement_code = f"SIM-T-{unique_id}"
            consignment_code = f"SHP-{unique_id}"

            params.update({
                "movement_code": movement_code,
                "consignment_code": consignment_code,
                "capacity": data.capacity_t,
                "load": data.load_t
            })

            result = conn.execute(
                text("""
                    INSERT INTO sim_trucks (
                        truck_code,
                        shipment_code,
                        route_id,
                        source_name,
                        destination_name,
                        coal_grade,
                        capacity_t,
                        load_t,
                        scheduled_departure,
                        scheduled_arrival,
                        actual_arrival,
                        current_lat,
                        current_lon,
                        current_speed_kmph,
                        distance_travelled_km,
                        distance_remaining_km,
                        previous_delay_min,
                        traffic_level,
                        status,
                        simulation_state,
                        created_at
                    )
                    VALUES (
                        :movement_code,
                        :consignment_code,
                        :route_id,
                        :source,
                        :destination,
                        :coal_grade,
                        :capacity,
                        :load,
                        :departure,
                        :scheduled_arrival,
                        :actual_arrival,
                        :latitude,
                        :longitude,
                        0,
                        0,
                        :distance,
                        0,
                        'LOW',
                        'PLANNED',
                        'SIMULATED',
                        :created_at
                    )
                """),
                params
            )

        else:

            movement_code = f"SIM-R-{unique_id}"
            consignment_code = f"RAKE-{unique_id}"

            params.update({
                "movement_code": movement_code,
                "consignment_code": consignment_code,
                "wagon_count": data.wagon_count,
                "payload": data.payload_per_wagon_t,
                "tonnage": (
                    data.wagon_count
                    * data.payload_per_wagon_t
                )
            })

            result = conn.execute(
                text("""
                    INSERT INTO sim_rail_movements (
                        movement_code,
                        rake_id,
                        route_id,
                        source_name,
                        destination_name,
                        coal_grade,
                        wagon_count,
                        payload_per_wagon_t,
                        tonnage,
                        scheduled_departure,
                        scheduled_arrival,
                        actual_departure,
                        actual_arrival,
                        current_lat,
                        current_lon,
                        current_speed_kmph,
                        distance_travelled_km,
                        distance_remaining_km,
                        previous_delay_min,
                        status,
                        simulation_state,
                        created_at
                    )
                    VALUES (
                        :movement_code,
                        :consignment_code,
                        :route_id,
                        :source,
                        :destination,
                        :coal_grade,
                        :wagon_count,
                        :payload,
                        :tonnage,
                        :departure,
                        :scheduled_arrival,
                        :departure,
                        :actual_arrival,
                        :latitude,
                        :longitude,
                        0,
                        0,
                        :distance,
                        0,
                        'PLANNED',
                        'SIMULATED',
                        :created_at
                    )
                """),
                params
            )

        internal_id = result.lastrowid

        duration = (
            actual_arrival - data.scheduled_departure
        ).total_seconds()

        telemetry = []

        for index, point in enumerate(points):

            progress = index / (len(points) - 1)

            telemetry.append({
                "internal_id": internal_id,
                "recorded_at": (
                    data.scheduled_departure
                    + timedelta(seconds=duration * progress)
                ),
                "latitude": point["latitude"],
                "longitude": point["longitude"],
                "speed": (
                    0 if index in (0, len(points) - 1)
                    else round(distance / (duration / 3600), 2)
                ),
                "travelled": round(distance * progress, 2),
                "remaining": round(distance * (1 - progress), 2),
                "segment": f"Segment {index + 1}",
                "delay": round(simulated_delay * progress, 2)
            })

        if data.movement_type == "ROAD":

            telemetry_query = text("""
                INSERT INTO sim_truck_telemetry (
                    truck_id,
                    recorded_at,
                    latitude,
                    longitude,
                    speed_kmph,
                    distance_travelled_km,
                    distance_remaining_km,
                    road_segment,
                    traffic_level,
                    delay_min,
                    weather_code,
                    source
                )
                VALUES (
                    :internal_id,
                    :recorded_at,
                    :latitude,
                    :longitude,
                    :speed,
                    :travelled,
                    :remaining,
                    :segment,
                    'LOW',
                    :delay,
                    0,
                    'TRUCK_REPLAY_SIMULATOR'
                )
            """)

        else:

            telemetry_query = text("""
                INSERT INTO sim_rail_telemetry (
                    rail_id,
                    recorded_at,
                    latitude,
                    longitude,
                    speed_kmph,
                    distance_travelled_km,
                    distance_remaining_km,
                    segment_name,
                    delay_min,
                    weather_code,
                    source
                )
                VALUES (
                    :internal_id,
                    :recorded_at,
                    :latitude,
                    :longitude,
                    :speed,
                    :travelled,
                    :remaining,
                    :segment,
                    :delay,
                    0,
                    'REPLAY_SIMULATOR'
                )
            """)

        conn.execute(telemetry_query, telemetry)

    return {
        "message": "Consignment created successfully",
        "movement_code": movement_code,
        "consignment_code": consignment_code,
        "scheduled_arrival": scheduled_arrival,
        "status": "PLANNED",
        "simulation_state": "SIMULATED",
        "telemetry_points": len(telemetry)
    }
