import { StrictMode } from "react";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App.jsx";
import api, {
  clearRefreshSessionHint,
  getRefreshSessionHint,
  initializeCsrf,
  refreshAccessToken,
  setRefreshSessionHint,
} from "./api/client.js";
import { useAuthStore } from "./store/auth.js";

vi.mock("./api/client.js", () => ({
  default: { get: vi.fn(), post: vi.fn() },
  clearRefreshSessionHint: vi.fn(),
  getRefreshSessionHint: vi.fn(),
  initializeCsrf: vi.fn(),
  refreshAccessToken: vi.fn(),
  setRefreshSessionHint: vi.fn(),
}));

describe("App authentication bootstrap", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAuthStore.setState({ accessToken: null, profile: null, ready: false });
  });

  afterEach(cleanup);

  it("does not call refresh when there is no refresh-session hint", async () => {
    getRefreshSessionHint.mockReturnValue(null);
    initializeCsrf.mockResolvedValue({ hasRefreshSession: false });
    render(
      <MemoryRouter initialEntries={["/login"]}>
        <App />
      </MemoryRouter>,
    );

    expect(await screen.findByRole("button", { name: "Sign in" })).toBeInTheDocument();
    expect(refreshAccessToken).not.toHaveBeenCalled();
    expect(initializeCsrf).toHaveBeenCalledTimes(1);
    expect(api.post).not.toHaveBeenCalled();
    expect(setRefreshSessionHint).toHaveBeenCalledWith(false);
  });

  it("deduplicates startup refresh under React StrictMode", async () => {
    getRefreshSessionHint.mockReturnValue(true);
    refreshAccessToken.mockResolvedValue("fresh-access-token");
    api.get.mockResolvedValue({
      data: { username: "member", display_name: "Member", visibility: "public" },
    });

    render(
      <StrictMode>
        <MemoryRouter initialEntries={["/"]}>
          <App />
        </MemoryRouter>
      </StrictMode>,
    );

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith("/auth/me/");
    });
    expect(refreshAccessToken).toHaveBeenCalledTimes(1);
  });

  it("treats a stale refresh credential as logged out without a boot error", async () => {
    getRefreshSessionHint.mockReturnValue(true);
    refreshAccessToken.mockRejectedValue({ response: { status: 401 } });

    render(
      <MemoryRouter initialEntries={["/login"]}>
        <App />
      </MemoryRouter>,
    );

    expect(await screen.findByRole("button", { name: "Sign in" })).toBeInTheDocument();
    expect(clearRefreshSessionHint).toHaveBeenCalled();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});
