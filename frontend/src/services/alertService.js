
import api from "./api";


export const getAlerts = async (params = {}) => {

    const response = await api.get(
        "/alerts",
        { params }
    );

    return response.data;
};


export const getAlertSummary = async (params = {}) => {

    const response = await api.get(
        "/alerts/summary",
        { params }
    );

    return response.data;
};


export const generateAlerts = async (timestamp) => {

    const response = await api.post(
        "/alerts/generate",
        { timestamp }
    );

    return response.data;
};


export const acknowledgeAlert = async (alertId) => {

    const response = await api.patch(
        `/alerts/${alertId}/acknowledge`
    );

    return response.data;
};


export const resolveAlert = async (alertId) => {

    const response = await api.patch(
        `/alerts/${alertId}/resolve`
    );

    return response.data;
};


export const reopenAlert = async (alertId) => {

    const response = await api.patch(
        `/alerts/${alertId}/reopen`
    );

    return response.data;
};
