import api from "./api";

export const getShipments = async () => {
    const response = await api.get("/shipments");
    return response.data;
};

export const getShipmentRoutes = async () => {
    const response = await api.get("/shipments/routes");
    return response.data;
};

export const createConsignment = async (data) => {
    const response = await api.post("/shipments", data);
    return response.data;
};