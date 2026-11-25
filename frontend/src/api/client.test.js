import { AxiosError } from "axios";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import api, { hasRefreshSessionHint } from "./client.js";
import { useAuthStore } from "../store/auth.js";

const originalAdapter = api.defaults.adapter;

function response(config, status, data) {
  return {
    data,
    status,
    statusText: status === 200 ? "OK" : "Unauthorized",
    headers: {},
    config,
    request: {},
  };
}

function unauthorized(config) {
  throw new AxiosError(
    "Unauthorized",
    AxiosError.ERR_BAD_REQUEST,
    config,
    undefined,
    response(config, 401, { detail: "Unauthorized." }),
  );
}

describe("Axios authentication refresh", () => {
  beforeEach(() => {
    window.localStorage.clear();
    useAuthStore.setState({ accessToken: null, profile: null, ready: true });
  });

  afterEach(() => {
    api.defaults.adapter = originalAdapter;
    window.localStorage.clear();
    useAuthStore.setState({ accessToken: null, profile: null, ready: false });
  });

  it("does not attempt refresh without a refresh-session hint", async () => {
    const requests = [];
    api.defaults.adapter = async (config) => {
      requests.push(config.url);
      unauthorized(config);
    };

    await expect(api.get("/auth/me/")).rejects.toMatchObject({
      response: { status: 401 },
    });
    expect(requests).toEqual(["/auth/me/"]);
  });

  it("shares one refresh request and retries a protected request once", async () => {
    const requests = [];
    let profileRequests = 0;
    let refreshRequests = 0;
    api.defaults.adapter = async (config) => {
      requests.push(config.url);
      if (config.url === "/auth/login/") {
        return response(config, 200, { access: "initial-access-token" });
      }
      if (config.url === "/auth/csrf/") {
        return response(config, 200, { csrfToken: "test-csrf-token" });
      }
      if (config.url === "/auth/refresh/") {
        refreshRequests += 1;
        return response(config, 200, { access: "fresh-access-token" });
      }
      if (config.url === "/auth/me/") {
        profileRequests += 1;
        if (profileRequests === 1) unauthorized(config);
        return response(config, 200, { username: "member" });
      }
      throw new Error(`Unexpected request: ${config.url}`);
    };

    await api.post("/auth/login/", {});
    useAuthStore.getState().setAccessToken("expired-access-token");
    const { data } = await api.get("/auth/me/");

    expect(data.username).toBe("member");
    expect(profileRequests).toBe(2);
    expect(refreshRequests).toBe(1);
    expect(useAuthStore.getState().accessToken).toBe("fresh-access-token");
    expect(hasRefreshSessionHint()).toBe(true);
  });

  it("stops after one retry and clears a rejected session", async () => {
    let refreshRequests = 0;
    api.defaults.adapter = async (config) => {
      if (config.url === "/auth/login/") {
        return response(config, 200, { access: "initial-access-token" });
      }
      if (config.url === "/auth/csrf/") {
        return response(config, 200, { csrfToken: "test-csrf-token" });
      }
      if (config.url === "/auth/refresh/") {
        refreshRequests += 1;
        return response(config, 200, { access: "fresh-access-token" });
      }
      if (config.url === "/auth/me/") unauthorized(config);
      throw new Error(`Unexpected request: ${config.url}`);
    };

    await api.post("/auth/login/", {});
    useAuthStore.getState().setAccessToken("expired-access-token");
    await expect(api.get("/auth/me/")).rejects.toMatchObject({
      response: { status: 401 },
    });

    expect(refreshRequests).toBe(1);
    expect(hasRefreshSessionHint()).toBe(false);
    expect(useAuthStore.getState().accessToken).toBeNull();
  });
});
