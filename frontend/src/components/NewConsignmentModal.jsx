
import { useEffect, useState } from "react";
import {
    createConsignment,
    getShipmentRoutes
} from "../services/shipmentService";

import "./NewConsignmentModal.css";

function NewConsignmentModal({ onClose, onSuccess }) {

    const [routes, setRoutes] = useState([]);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");

    const [form, setForm] = useState({
        movement_type: "ROAD",
        route_id: "",
        coal_grade: "GCV-4200",
        scheduled_departure: "",
        capacity_t: 35,
        load_t: 30,
        wagon_count: 58,
        payload_per_wagon_t: 60
    });

    useEffect(() => {
        getShipmentRoutes()
            .then(setRoutes)
            .catch(() => setError("Unable to load routes."));
    }, []);

    const update = (event) => {
        const { name, value } = event.target;

        setForm(previous => ({
            ...previous,
            [name]: value,
            ...(name === "movement_type"
                ? { route_id: "" }
                : {})
        }));
    };

    const filteredRoutes = routes.filter(
        route => route.movement_type === form.movement_type
    );

    const selectedRoute = routes.find(
        route => String(route.route_id) === String(form.route_id)
    );

    const tonnage = form.movement_type === "ROAD"
        ? Number(form.load_t)
        : Number(form.wagon_count)
          * Number(form.payload_per_wagon_t);

    const handleSubmit = async (event) => {

        event.preventDefault();
        setLoading(true);
        setError("");

        const payload = {
            movement_type: form.movement_type,
            route_id: Number(form.route_id),
            coal_grade: form.coal_grade,
            scheduled_departure: form.scheduled_departure
        };

        if (form.movement_type === "ROAD") {

            payload.capacity_t = Number(form.capacity_t);
            payload.load_t = Number(form.load_t);

        } else {

            payload.wagon_count = Number(form.wagon_count);
            payload.payload_per_wagon_t =
                Number(form.payload_per_wagon_t);
        }

        try {

            const result = await createConsignment(payload);
            onSuccess(result);

        } catch (err) {

            const detail = err.response?.data?.detail;

            setError(
                typeof detail === "string"
                    ? detail
                    : "Unable to create consignment. Check your inputs."
            );

        } finally {

            setLoading(false);
        }
    };

    return (
        <div className="consignment-overlay">

            <div className="consignment-modal"
                 role="dialog"
                 aria-modal="true"
                 aria-labelledby="consignment-title">

                <div className="consignment-header">

                    <div>
                        <h2 id="consignment-title">
                            New Consignment
                        </h2>
                        <p>Schedule a simulated coal shipment.</p>
                    </div>

                    <button
                        type="button"
                        className="consignment-close"
                        onClick={onClose}
                        disabled={loading}
                        aria-label="Close"
                    >
                        ×
                    </button>

                </div>

                <form onSubmit={handleSubmit}>

                    <h4>Transportation Details</h4>

                    <div className="consignment-grid">

                        <label>
                            Transportation Mode

                            <select
                                name="movement_type"
                                value={form.movement_type}
                                onChange={update}
                            >
                                <option value="ROAD">Road</option>
                                <option value="RAIL">Railway</option>
                            </select>
                        </label>

                        <label>
                            Transportation Route

                            <select
                                name="route_id"
                                value={form.route_id}
                                onChange={update}
                                required
                            >
                                <option value="">
                                    Select Route
                                </option>

                                {filteredRoutes.map(route => (
                                    <option
                                        key={route.route_id}
                                        value={route.route_id}
                                    >
                                        {route.source_name}
                                        {" → "}
                                        {route.destination_name}
                                    </option>
                                ))}
                            </select>
                        </label>

                    </div>

                    <h4>Cargo Details</h4>

                    <label>
                        Coal Grade

                        <select
                            name="coal_grade"
                            value={form.coal_grade}
                            onChange={update}
                        >
                            {[
                                "GCV-4000",
                                "GCV-4200",
                                "GCV-4300",
                                "GCV-4500"
                            ].map(grade => (
                                <option key={grade}>
                                    {grade}
                                </option>
                            ))}
                        </select>
                    </label>

                    <div className="consignment-grid">

                        {form.movement_type === "ROAD" ? (
                            <>
                                <label>
                                    Truck Capacity (T)

                                    <input
                                        type="number"
                                        name="capacity_t"
                                        min="0.01"
                                        step="0.01"
                                        value={form.capacity_t}
                                        onChange={update}
                                        required
                                    />
                                </label>

                                <label>
                                    Coal Load (T)

                                    <input
                                        type="number"
                                        name="load_t"
                                        min="0.01"
                                        max={form.capacity_t}
                                        step="0.01"
                                        value={form.load_t}
                                        onChange={update}
                                        required
                                    />
                                </label>
                            </>
                        ) : (
                            <>
                                <label>
                                    Number of Wagons

                                    <input
                                        type="number"
                                        name="wagon_count"
                                        min="1"
                                        step="1"
                                        value={form.wagon_count}
                                        onChange={update}
                                        required
                                    />
                                </label>

                                <label>
                                    Payload per Wagon (T)

                                    <input
                                        type="number"
                                        name="payload_per_wagon_t"
                                        min="0.01"
                                        step="0.01"
                                        value={form.payload_per_wagon_t}
                                        onChange={update}
                                        required
                                    />
                                </label>
                            </>
                        )}

                    </div>

                    <h4>Scheduling</h4>

                    <label>
                        Scheduled Departure

                        <input
                            type="datetime-local"
                            name="scheduled_departure"
                            value={form.scheduled_departure}
                            onChange={update}
                            required
                        />
                    </label>

                    <div className="consignment-summary">

                        <strong>Consignment Summary</strong>

                        <p>
                            Distance:
                            {" "}
                            {selectedRoute
                                ? `${selectedRoute.distance_km} km`
                                : "Select a route"}
                        </p>

                        <p>
                            Total Tonnage:
                            {" "}
                            {tonnage.toLocaleString()} T
                        </p>

                        <p>Initial Status: PLANNED</p>
                        <p>Mode: SIMULATION</p>

                    </div>

                    {error && (
                        <div className="consignment-error">
                            {error}
                        </div>
                    )}

                    <div className="consignment-actions">

                        <button
                            type="button"
                            className="consignment-secondary"
                            onClick={onClose}
                            disabled={loading}
                        >
                            Cancel
                        </button>

                        <button
                            type="submit"
                            className="consignment-primary"
                            disabled={loading}
                        >
                            {loading
                                ? "Creating..."
                                : "Create Consignment"}
                        </button>

                    </div>

                </form>

            </div>

        </div>
    );
}

export default NewConsignmentModal;
