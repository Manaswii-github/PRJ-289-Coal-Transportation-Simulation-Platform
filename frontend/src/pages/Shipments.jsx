
import { useEffect, useState } from "react";
import DashboardLayout from "../layouts/DashboardLayout";
import NewConsignmentModal from "../components/NewConsignmentModal";
import { getShipments } from "../services/shipmentService";

function Shipments() {

    const [shipments, setShipments] = useState([]);
    const [showModal, setShowModal] = useState(false);
    const [search, setSearch] = useState("");
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [success, setSuccess] = useState("");

    const loadShipments = async () => {

        setLoading(true);
        setError("");

        try {

            const data = await getShipments();
            setShipments(data);

        } catch {

            setError("Unable to fetch consignments.");

        } finally {

            setLoading(false);
        }
    };

    useEffect(() => {
        loadShipments();
    }, []);

    const handleSuccess = (result) => {

        setShowModal(false);

        setSuccess(
            `Consignment ${result.consignment_code} created successfully.`
        );

        loadShipments();
    };

    const filteredShipments = shipments.filter(shipment => {

        const searchable = [
            shipment.consignment_code,
            shipment.movement_code,
            shipment.source_name,
            shipment.destination_name,
            shipment.movement_type,
            shipment.status
        ].join(" ").toLowerCase();

        return searchable.includes(search.toLowerCase());
    });

    return (
        <DashboardLayout>

            <div className="dashboard-header">

                <div>
                    <h1>Shipments</h1>
                    <p>Manage and monitor coal consignments.</p>
                </div>

                <button
                    className="consignment-primary"
                    onClick={() => {
                        setSuccess("");
                        setShowModal(true);
                    }}
                >
                    + New Consignment
                </button>

            </div>

            {success && (
                <div className="shipment-success">
                    {success}
                </div>
            )}

            {error && (
                <div className="consignment-error">
                    {error}
                </div>
            )}

            <div className="shipment-toolbar">

                <strong>
                    {filteredShipments.length} Consignments
                </strong>

                <input
                    className="shipment-search"
                    placeholder="Search consignments..."
                    value={search}
                    onChange={event => setSearch(event.target.value)}
                />

            </div>

            <div className="shipment-table-container">

                <table className="shipment-table">

                    <thead>
                        <tr>
                            <th>Consignment ID</th>
                            <th>Mode</th>
                            <th>Source</th>
                            <th>Destination</th>
                            <th>Coal Grade</th>
                            <th>Tonnage</th>
                            <th>Departure</th>
                            <th>Status</th>
                        </tr>
                    </thead>

                    <tbody>

                        {loading ? (
                            <tr>
                                <td colSpan="8">
                                    Loading consignments...
                                </td>
                            </tr>
                        ) : filteredShipments.length === 0 ? (
                            <tr>
                                <td colSpan="8">
                                    No consignments found.
                                </td>
                            </tr>
                        ) : (
                            filteredShipments.map(shipment => (
                                <tr key={shipment.movement_code}>

                                    <td>
                                        <strong>
                                            {shipment.consignment_code}
                                        </strong>
                                    </td>

                                    <td>{shipment.movement_type}</td>

                                    <td>{shipment.source_name}</td>

                                    <td>{shipment.destination_name}</td>

                                    <td>{shipment.coal_grade}</td>

                                    <td>
                                        {Number(
                                            shipment.tonnage
                                        ).toLocaleString()} T
                                    </td>

                                    <td>
                                        {shipment.scheduled_departure
                                            ?.replace("T", " ")
                                            .slice(0, 16)}
                                    </td>

                                    <td>
                                        <span className="shipment-status">
                                            {shipment.status}
                                        </span>
                                    </td>

                                </tr>
                            ))
                        )}

                    </tbody>

                </table>

            </div>

            {showModal && (
                <NewConsignmentModal
                    onClose={() => setShowModal(false)}
                    onSuccess={handleSuccess}
                />
            )}

        </DashboardLayout>
    );
}

export default Shipments;
