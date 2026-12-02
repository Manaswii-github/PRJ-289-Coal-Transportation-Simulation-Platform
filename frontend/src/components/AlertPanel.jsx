
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { getAlerts } from "../services/alertService";


function AlertPanel() {

    const [alerts, setAlerts] = useState([]);
    const [total, setTotal] = useState(0);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");


    const loadAlerts = async () => {

        try {

            const data = await getAlerts({
                status: "OPEN",
                limit: 5
            });

            setAlerts(data.alerts || []);
            setTotal(data.total || 0);
            setError("");

        } catch (err) {

            console.error(err);

            setError("Unable to load alerts.");

        } finally {

            setLoading(false);

        }
    };


    useEffect(() => {

        loadAlerts();

        const timer = setInterval(
            loadAlerts,
            30000
        );

        return () => clearInterval(timer);

    }, []);


    const formatTime = (timestamp) => {

        if (!timestamp) return "-";

        return timestamp
            .replace("T", " ")
            .slice(0, 16);

    };


    return (

        <div className="panel alert-panel">

            <div className="panel-header">

                <div>

                    <h3>Alerts</h3>

                    <p>
                        Open simulation alerts
                    </p>

                </div>

                <span className="alert-count">
                    {total}
                </span>

            </div>


            {loading && (

                <div className="empty-state">
                    Loading alerts...
                </div>

            )}


            {error && (

                <div className="empty-state">
                    {error}
                </div>

            )}


            {!loading && !error && alerts.length === 0 && (

                <div className="empty-state">
                    No open alerts.
                </div>

            )}


            <div className="alert-list">

                {alerts.map(alert => (

                    <div
                        className={
                            `alert-item ${
                                alert.severity.toLowerCase()
                            }`
                        }
                        key={alert.alert_id}
                    >

                        <div
                            className="alert-indicator"
                            style={{
                                background: {
                                    CRITICAL: "#dc2626",
                                    HIGH: "#ea580c",
                                    WARNING: "#ca8a04",
                                    INFO: "#2563eb",
                                    SUCCESS: "#16a34a"
                                }[alert.severity]
                            }}
                        />


                        <div className="alert-content">

                            <div className="alert-top">

                                <span className="alert-severity">
                                    {alert.severity}
                                </span>

                                <span className="alert-time">
                                    {formatTime(
                                        alert.event_timestamp
                                    )}
                                </span>

                            </div>


                            <h4>
                                {alert.title}
                            </h4>


                            <p>

                                <strong>
                                    {alert.movement_code}
                                </strong>

                                {" · "}

                                {alert.message}

                            </p>

                        </div>

                    </div>

                ))}

            </div>


            <Link
                className="view-all-alerts"
                to="/alerts"
            >

                View All Alerts

                <span aria-hidden="true">
                    →
                </span>

            </Link>

        </div>

    );

}


export default AlertPanel;
