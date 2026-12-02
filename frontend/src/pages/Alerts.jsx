
import { useEffect, useState } from "react";

import DashboardLayout from "../layouts/DashboardLayout";

import {
    getAlerts,
    getAlertSummary,
    generateAlerts,
    acknowledgeAlert,
    resolveAlert,
    reopenAlert
} from "../services/alertService";

import "./Alerts.css";


const PAGE_SIZE = 25;


function Alerts() {

    const [alerts, setAlerts] = useState([]);
    const [summary, setSummary] = useState({});
    const [total, setTotal] = useState(0);

    const [severity, setSeverity] = useState("ALL");
    const [status, setStatus] = useState("ALL");
    const [movementType, setMovementType] = useState("ALL");

    const [search, setSearch] = useState("");
    const [page, setPage] = useState(0);

    const [timestamp, setTimestamp] = useState("");

    const [loading, setLoading] = useState(true);
    const [generating, setGenerating] = useState(false);
    const [busyId, setBusyId] = useState(null);
    const [error, setError] = useState("");
    const [success, setSuccess] = useState("");

    const loadAlerts = async () => {

        try {

            setLoading(true);
            setError("");

            const timeFilter = timestamp
                ? { timestamp }
                : {};

            const [data, counts] = await Promise.all([

                getAlerts({
                    severity,
                    status,
                    movement_type: movementType,
                    search,
                    limit: PAGE_SIZE,
                    offset: page * PAGE_SIZE,
                    ...timeFilter
                }),

                getAlertSummary(timeFilter)

            ]);

            setAlerts(data.alerts || []);
            setTotal(data.total || 0);
            setSummary(counts);

        } catch (err) {

            console.error(err);

            setError("Unable to load alerts.");

        } finally {

            setLoading(false);

        }
    };


    useEffect(() => {

        loadAlerts();

    }, [
        severity,
        status,
        movementType,
        search,
        page,
        timestamp
    ]);


    const handleGenerate = async () => {

        if (!timestamp) {

            setError(
                "Select a simulation date and time."
            );

            return;
        }

        try {

            setGenerating(true);
            setError("");
            setSuccess("");

            await generateAlerts(timestamp);

            setSuccess(
                "Simulation alerts evaluated successfully."
            );

            await loadAlerts();

        } catch (err) {

            setError(
                err.response?.data?.detail ||
                "Unable to generate alerts."
            );

        } finally {

            setGenerating(false);

        }
    };


    const handleAction = async (alertId, action) => {

        try {

            setBusyId(alertId);
            setError("");
            setSuccess("");

            if (action === "acknowledge") {

                await acknowledgeAlert(alertId);

            } else if (action === "resolve") {

                await resolveAlert(alertId);

            } else {

                await reopenAlert(alertId);

            }

            setSuccess("Alert updated successfully.");

            await loadAlerts();

        } catch (err) {

            setError("Unable to update alert.");

        } finally {

            setBusyId(null);

        }
    };


    const changeFilter = (setter, value) => {

        setter(value);
        setPage(0);

    };


    const formatDate = (value) => {

        if (!value) return "-";

        return value.replace("T", " ").slice(0, 19);

    };


    const cards = [

        {
            label: "TOTAL ALERTS",
            value: summary.total,
            color: "neutral"
        },

        {
            label: "CRITICAL",
            value: summary.critical,
            color: "critical"
        },

        {
            label: "HIGH PRIORITY",
            value: summary.high,
            color: "high"
        },

        {
            label: "OPEN",
            value: summary.open,
            color: "warning"
        },

        {
            label: "RESOLVED",
            value: summary.resolved,
            color: "success"
        }

    ];


    return (

        <DashboardLayout>

            <main className="page-container alerts-page">

                <div className="dashboard-hero">

                    <div>

                        <span className="eyebrow">
                            OPERATIONS / ALERT MANAGEMENT
                        </span>

                        <h1>
                            Alerts & Notifications
                            <span>.</span>
                        </h1>

                        <p>
                            Monitor transportation exceptions
                            and manage simulation alerts.
                        </p>

                    </div>

                    <div className="hero-status">

                        <span className="live-dot" />

                        <div>

                            <strong>
                                SIMULATION MODE
                            </strong>

                            <small>
                                Database-driven alerts
                            </small>

                        </div>

                    </div>

                </div>


                {error && (

                    <div className="alerts-error">
                        {error}
                    </div>

                )}


                {success && (

                    <div className="alerts-success">
                        {success}
                    </div>

                )}


                <div className="alerts-stats">

                    {cards.map(card => (

                        <div
                            key={card.label}
                            className={
                                `alerts-stat ${card.color}`
                            }
                        >

                            <span>
                                {card.label}
                            </span>

                            <strong>
                                {card.value ?? 0}
                            </strong>

                        </div>

                    ))}

                </div>


                <div className="content-card">

                    <div className="alerts-toolbar">

                        <div className="alerts-field">

                            <label>
                                SIMULATION TIMESTAMP
                            </label>

                            <input
                                type="datetime-local"
                                value={timestamp}
                                onChange={event =>
                                    changeFilter(
                                        setTimestamp,
                                        event.target.value
                                    )
                                }
                            />

                        </div>


                        <button
                            className="alerts-primary"
                            onClick={handleGenerate}
                            disabled={generating || !timestamp}
                        >

                            {generating
                                ? "Evaluating..."
                                : "Generate Alerts"}

                        </button>


                        <button
                            className="alerts-secondary"
                            onClick={loadAlerts}
                            disabled={loading}
                        >
                            Refresh
                        </button>


                        <button
                            className="alerts-secondary"
                            onClick={() =>
                                changeFilter(setTimestamp, "")
                            }
                        >
                            All History
                        </button>

                    </div>

                </div>


                <div className="content-card alerts-register">

                    <div className="alerts-register-header">

                        <div>

                            <span className="section-kicker">
                                EXCEPTION REGISTER
                            </span>

                            <h2>
                                Operational Alerts
                            </h2>

                        </div>

                        <span>
                            {total} alerts
                        </span>

                    </div>


                    <div className="alerts-filters">

                        <input
                            placeholder="Search movement or alert..."
                            value={search}
                            onChange={event =>
                                changeFilter(
                                    setSearch,
                                    event.target.value
                                )
                            }
                        />


                        <select
                            value={severity}
                            onChange={event =>
                                changeFilter(
                                    setSeverity,
                                    event.target.value
                                )
                            }
                        >

                            <option value="ALL">
                                All severities
                            </option>

                            <option value="CRITICAL">
                                Critical
                            </option>

                            <option value="HIGH">
                                High
                            </option>

                            <option value="WARNING">
                                Warning
                            </option>

                            <option value="INFO">
                                Info
                            </option>

                            <option value="SUCCESS">
                                Success
                            </option>

                        </select>


                        <select
                            value={status}
                            onChange={event =>
                                changeFilter(
                                    setStatus,
                                    event.target.value
                                )
                            }
                        >

                            <option value="ALL">
                                All statuses
                            </option>

                            <option value="OPEN">
                                Open
                            </option>

                            <option value="ACKNOWLEDGED">
                                Acknowledged
                            </option>

                            <option value="RESOLVED">
                                Resolved
                            </option>

                        </select>


                        <select
                            value={movementType}
                            onChange={event =>
                                changeFilter(
                                    setMovementType,
                                    event.target.value
                                )
                            }
                        >

                            <option value="ALL">
                                Rail + Road
                            </option>

                            <option value="RAIL">
                                Rail
                            </option>

                            <option value="ROAD">
                                Road
                            </option>

                        </select>

                    </div>


                    {loading ? (

                        <div className="alerts-empty">
                            Loading alerts...
                        </div>

                    ) : alerts.length === 0 ? (

                        <div className="alerts-empty">

                            <h3>No alerts found</h3>

                            <p>
                                Select a simulation timestamp
                                and generate alerts, or run
                                Live Tracking.
                            </p>

                        </div>

                    ) : (

                        <div className="alerts-items">

                            {alerts.map(alert => (

                                <div
                                    key={alert.alert_id}
                                    className={
                                        `operational-alert ${
                                            alert.severity.toLowerCase()
                                        }`
                                    }
                                >

                                    <div className="operational-alert-content">

                                        <div className="operational-alert-meta">

                                            <span
                                                className={
                                                    `severity-tag ${
                                                        alert.severity.toLowerCase()
                                                    }`
                                                }
                                            >
                                                {alert.severity}
                                            </span>

                                            <span className="alert-status-tag">
                                                {alert.status}
                                            </span>

                                            <span>
                                                {formatDate(
                                                    alert.event_timestamp
                                                )}
                                            </span>

                                        </div>


                                        <h3>
                                            {alert.title}
                                        </h3>


                                        <div className="alert-movement-code">

                                            {alert.movement_type === "RAIL"
                                                ? "Rail"
                                                : "Road"}

                                            {" · "}

                                            {alert.movement_code}

                                        </div>


                                        <p>
                                            {alert.message}
                                        </p>

                                    </div>


                                    <div className="alert-actions">

                                        {alert.status === "OPEN" && (

                                            <button
                                                className="alerts-secondary"
                                                disabled={
                                                    busyId === alert.alert_id
                                                }
                                                onClick={() =>
                                                    handleAction(
                                                        alert.alert_id,
                                                        "acknowledge"
                                                    )
                                                }
                                            >
                                                Acknowledge
                                            </button>

                                        )}


                                        {alert.status !== "RESOLVED" ? (

                                            <button
                                                className="alerts-resolve"
                                                disabled={
                                                    busyId === alert.alert_id
                                                }
                                                onClick={() =>
                                                    handleAction(
                                                        alert.alert_id,
                                                        "resolve"
                                                    )
                                                }
                                            >
                                                Resolve
                                            </button>

                                        ) : (

                                            <button
                                                className="alerts-secondary"
                                                disabled={
                                                    busyId === alert.alert_id
                                                }
                                                onClick={() =>
                                                    handleAction(
                                                        alert.alert_id,
                                                        "reopen"
                                                    )
                                                }
                                            >
                                                Reopen
                                            </button>

                                        )}

                                    </div>

                                </div>

                            ))}

                        </div>

                    )}


                    <div className="alerts-pagination">

                        <button
                            className="alerts-secondary"
                            disabled={page === 0 || loading}
                            onClick={() =>
                                setPage(current => current - 1)
                            }
                        >
                            Previous
                        </button>

                        <span>

                            Page {page + 1} of{" "}

                            {Math.max(
                                1,
                                Math.ceil(total / PAGE_SIZE)
                            )}

                        </span>

                        <button
                            className="alerts-secondary"
                            disabled={
                                (page + 1) * PAGE_SIZE >= total ||
                                loading
                            }
                            onClick={() =>
                                setPage(current => current + 1)
                            }
                        >
                            Next
                        </button>

                    </div>

                </div>

            </main>

        </DashboardLayout>

    );

}


export default Alerts;
