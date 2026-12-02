
from datetime import datetime

from sqlalchemy import text

from app.database.connection import get_engine


def generate_alerts(movements, simulation_time):

    if isinstance(simulation_time, str):
        simulation_time = datetime.fromisoformat(
            simulation_time
        )

    alerts = []

    def add_alert(
        movement,
        alert_type,
        severity,
        title,
        message,
        event_timestamp=None
    ):

        alerts.append({
            "movement_code": movement["movement_code"],
            "movement_type": movement["movement_type"],
            "alert_type": alert_type,
            "severity": severity,
            "title": title,
            "message": message,
            "event_timestamp": (
                event_timestamp or simulation_time
            )
        })

    for movement in movements:

        code = movement["movement_code"]

        status = movement.get(
            "replay_status", "PLANNED"
        )

        delay = float(
            movement.get("delay_min") or 0
        )

        predicted_delay = float(
            movement.get("predicted_delay_min") or 0
        )

        departure = datetime.fromisoformat(
            movement["scheduled_departure"]
        )

        arrival = datetime.fromisoformat(
            movement["actual_arrival"]
        )

        active = departure <= simulation_time < arrival

        if simulation_time >= departure:

            add_alert(
                movement,
                "DEPARTURE",
                "INFO",
                "Consignment Departed",
                f"{code} departed from "
                f"{movement['source_name']}.",
                departure
            )

        if simulation_time >= arrival:

            add_alert(
                movement,
                "ARRIVAL",
                "SUCCESS",
                "Consignment Delivered",
                f"{code} reached "
                f"{movement['destination_name']}.",
                arrival
            )

        if not active:
            continue

        if delay >= 120:

            add_alert(
                movement,
                "CRITICAL_DELAY",
                "CRITICAL",
                "Critical Transportation Delay",
                f"{code} is delayed by "
                f"{delay:.0f} minutes."
            )

        elif delay >= 30:

            add_alert(
                movement,
                "TRANSPORT_DELAY",
                "HIGH",
                "Transportation Delay",
                f"{code} is delayed by "
                f"{delay:.0f} minutes."
            )

        if predicted_delay >= 30:

            add_alert(
                movement,
                "PREDICTED_DELAY",
                "WARNING",
                "Predicted ETA Delay",
                f"ML predicts a delay of "
                f"{predicted_delay:.0f} minutes "
                f"for {code}."
            )

        if status == "STOPPED":

            add_alert(
                movement,
                "VEHICLE_STOPPED",
                "HIGH",
                "Vehicle Stopped",
                f"{code} is stationary during transit."
            )

    if not alerts:
        return 0

    sql = text(
        """
        INSERT INTO sim_alerts (
            movement_code,
            movement_type,
            alert_type,
            severity,
            title,
            message,
            event_timestamp
        )
        VALUES (
            :movement_code,
            :movement_type,
            :alert_type,
            :severity,
            :title,
            :message,
            :event_timestamp
        )
        ON DUPLICATE KEY UPDATE
            message = IF(
                VALUES(event_timestamp) < event_timestamp,
                VALUES(message),
                message
            ),
            event_timestamp = LEAST(
                event_timestamp,
                VALUES(event_timestamp)
            )
        """
    )

    with get_engine().begin() as connection:

        connection.execute(
            sql,
            alerts
        )

    return len(alerts)
