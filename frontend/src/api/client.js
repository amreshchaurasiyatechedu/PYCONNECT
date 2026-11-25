import axios from "axios";
import { useAuthStore } from "../store/auth.js";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api/v1",
  withCredentials: true,
  headers: { "Content-Type": "application/json" },
});

let csrfToken = "";
let csrfData;
let csrfRequest;
let refreshRequest;
const refreshSessionHintKey = "pyconnect.refresh-session";

export function getRefreshSessionHint() {
  if (typeof window === "undefined") return null;
  const value = window.localStorage.getItem(refreshSessionHintKey);
  if (value === "1") return true;
  if (value === "0") return false;
  return null;
}

export function hasRefreshSessionHint() {
  return getRefreshSessionHint() === true;
}

export function setRefreshSessionHint(available) {
  if (typeof window !== "undefined") {
    window.localStorage.setItem(refreshSessionHintKey, available ? "1" : "0");
  }
}

export function clearRefreshSessionHint() {
  setRefreshSessionHint(false);
}

export function initializeCsrf() {
  if (csrfData) return Promise.resolve(csrfData);
  if (!csrfRequest) {
    csrfRequest = api.get("/auth/csrf/").then(({ data }) => {
      csrfToken = data.csrfToken;
      csrfData = data;
      return data;
    }).finally(() => {
      csrfRequest = undefined;
    });
  }
  return csrfRequest;
}

export function refreshAccessToken() {
  if (!refreshRequest) {
    refreshRequest = initializeCsrf()
      .then(() => api.post("/auth/refresh/"))
      .then(({ data }) => data.access)
      .catch((error) => {
        if (error.response?.status === 401) clearRefreshSessionHint();
        throw error;
      })
      .finally(() => {
        refreshRequest = undefined;
      });
  }
  return refreshRequest;
}

api.interceptors.request.use((config) => {
  const accessToken = useAuthStore.getState().accessToken;
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`;
  if (csrfToken && !["get", "head", "options"].includes(config.method?.toLowerCase())) {
    config.headers["X-CSRFToken"] = csrfToken;
  }
  return config;
});

api.interceptors.response.use(
  (response) => {
    const url = response.config?.url || "";
    if (/\/auth\/(login|refresh)\//.test(url)) setRefreshSessionHint(true);
    if (/\/auth\/logout\//.test(url)) clearRefreshSessionHint();
    return response;
  },
  async (error) => {
    const original = error.config;
    const url = original?.url || "";
    if (
      error.response?.status !== 401 ||
      /\/auth\/(login|register|refresh|logout)\//.test(url)
    ) {
      return Promise.reject(error);
    }

    if (original?._retried) {
      clearRefreshSessionHint();
      useAuthStore.getState().clearSession();
      return Promise.reject(error);
    }

    if (!hasRefreshSessionHint()) {
      if (useAuthStore.getState().accessToken) {
        useAuthStore.getState().clearSession();
      }
      return Promise.reject(error);
    }

    original._retried = true;
    try {
      const accessToken = await refreshAccessToken();
      useAuthStore.getState().setAccessToken(accessToken);
      original.headers.Authorization = `Bearer ${accessToken}`;
      return api(original);
    } catch (refreshError) {
      clearRefreshSessionHint();
      useAuthStore.getState().clearSession();
      return Promise.reject(refreshError);
    }
  },
);

export default api;
