import { StrictMode } from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import AuthPage from "./AuthPage.jsx";
import AccountActionPage from "./AccountActionPage.jsx";
import api, { initializeCsrf } from "../api/client.js";
import { useAuthStore } from "../store/auth.js";

vi.mock("../api/client.js", () => ({
  default: { post: vi.fn(), get: vi.fn() },
  initializeCsrf: vi.fn(),
}));

describe("AuthPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAuthStore.getState().clearSession();
  });
  afterEach(() => {
    cleanup();
    useAuthStore.getState().clearSession();
  });

  it("shows registration password errors before making a request", async () => {
    render(<MemoryRouter><AuthPage mode="register" /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "joiner" } });
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "joiner@example.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "short" } });
    fireEvent.click(screen.getByRole("button", { name: /create account/i }));
    expect(await screen.findByText("Use at least 12 characters.")).toBeInTheDocument();
    expect(initializeCsrf).not.toHaveBeenCalled();
    expect(api.post).not.toHaveBeenCalled();
  });

  it("shows invalid registration email before making a request", async () => {
    render(<MemoryRouter><AuthPage mode="register" /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "joiner" } });
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "not-an-email" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "a-strong-password-123" } });
    fireEvent.click(screen.getByRole("button", { name: /create account/i }));

    expect(await screen.findByText("Enter a valid email address.")).toBeInTheDocument();
    expect(api.post).not.toHaveBeenCalled();
  });

  it("supports password visibility and submits the remember-me preference", async () => {
    api.post.mockResolvedValue({ data: { access: "access-token" } });
    api.get.mockResolvedValue({ data: { username: "joiner" } });
    render(<MemoryRouter><AuthPage mode="login" /></MemoryRouter>);

    fireEvent.change(screen.getByLabelText("Email or username"), { target: { value: "joiner" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "a-strong-password-123" } });
    fireEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(screen.getByLabelText("Password")).toHaveAttribute("type", "text");
    fireEvent.click(screen.getByLabelText("Remember me"));
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith("/auth/login/", {
        identifier: "joiner",
        password: "a-strong-password-123",
        remember_me: true,
      });
    });
  });

  it("stores the authenticated profile and redirects to the dashboard", async () => {
    const profile = { username: "member", display_name: "Member" };
    api.post.mockResolvedValue({ data: { access: "new-access-token" } });
    api.get.mockResolvedValue({ data: profile });
    render(
      <MemoryRouter initialEntries={["/login"]}>
        <Routes>
          <Route path="/login" element={<AuthPage mode="login" />} />
          <Route path="/" element={<p>Dashboard ready</p>} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText("Email or username"), {
      target: { value: "member@example.test" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "a-strong-password-123" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Dashboard ready")).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledWith("/auth/me/");
    expect(useAuthStore.getState().accessToken).toBe("new-access-token");
    expect(useAuthStore.getState().profile).toEqual(profile);
  });

  it("offers a verification resend after valid credentials identify a pending account", async () => {
    api.post
      .mockRejectedValueOnce({
        response: {
          status: 403,
          data: {
            code: "email_unverified",
            detail: "Verify your email address before signing in.",
          },
        },
      })
      .mockResolvedValueOnce({
        data: { detail: "If an unverified account exists, your request has been processed." },
      });
    render(<MemoryRouter><AuthPage mode="login" /></MemoryRouter>);

    fireEvent.change(screen.getByLabelText("Email or username"), {
      target: { value: "pending@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "a-strong-password-123" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Verify your email address before signing in.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Resend verification link" }));

    await waitFor(() => {
      expect(api.post).toHaveBeenNthCalledWith(
        2,
        "/auth/verify-email/resend/",
        { email: "pending@example.com" },
      );
    });
    expect(await screen.findByText(/your request has been processed/i)).toBeInTheDocument();
  });

  it("registers without signing in and offers verification resend", async () => {
    api.post
      .mockResolvedValueOnce({ data: { detail: "Your account was created. The mail backend accepted the verification message." } })
      .mockResolvedValueOnce({ data: { detail: "If an unverified account exists, your request has been processed." } });
    render(<MemoryRouter><AuthPage mode="register" /></MemoryRouter>);

    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "joiner" } });
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "joiner@example.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "a-strong-password-123" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByText(/mail backend accepted the verification message/i)).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledTimes(1);
    expect(api.post).toHaveBeenCalledWith("/auth/register/", {
      username: "joiner",
      email: "joiner@example.com",
      password: "a-strong-password-123",
    });

    fireEvent.click(screen.getByRole("button", { name: "Resend verification link" }));
    await waitFor(() => {
      expect(api.post).toHaveBeenNthCalledWith(2, "/auth/verify-email/resend/", { email: "joiner@example.com" });
    });
    expect(await screen.findByText(/your request has been processed/i)).toBeInTheDocument();
    expect(screen.queryByText(/verification link will be sent/i)).not.toBeInTheDocument();
  });

  it("does not imply provider acceptance guarantees inbox delivery", async () => {
    api.post.mockResolvedValue({
      data: {
        detail: "The mail backend accepted the verification message, but provider acceptance does not confirm inbox delivery.",
      },
    });
    render(<MemoryRouter><AuthPage mode="register" /></MemoryRouter>);

    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "joiner" } });
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "joiner@example.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "a-strong-password-123" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByText(/does not confirm inbox delivery/i)).toBeInTheDocument();
  });

  it("shows resend failures instead of reporting success", async () => {
    api.post
      .mockResolvedValueOnce({ data: { detail: "Your account was created." } })
      .mockRejectedValueOnce({ response: { data: { detail: "Too many requests." } } });
    render(<MemoryRouter><AuthPage mode="register" /></MemoryRouter>);

    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "joiner" } });
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "joiner@example.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "a-strong-password-123" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    fireEvent.click(await screen.findByRole("button", { name: "Resend verification link" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Too many requests.");
  });

  it("shows SMTP registration failures and keeps resend available", async () => {
    api.post.mockRejectedValue({
      response: { data: { detail: "Your account was created, but the verification email could not be delivered." } },
    });
    render(<MemoryRouter><AuthPage mode="register" /></MemoryRouter>);

    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "joiner" } });
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "joiner@example.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "a-strong-password-123" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("could not be delivered");
    expect(screen.getByRole("button", { name: "Resend verification link" })).toBeInTheDocument();
  });

  it("submits a password reset request without exposing account existence", async () => {
    api.post.mockResolvedValue({ data: { detail: "If an eligible account exists, password reset instructions will be sent." } });
    render(
      <MemoryRouter initialEntries={["/password-reset"]}>
        <AccountActionPage mode="request-reset" />
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "member@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Send reset link" }));

    expect(await screen.findByText(/if an eligible account exists/i)).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith("/auth/password-reset/", { email: "member@example.com" });
  });

  it("submits the token from the email verification URL fragment", async () => {
    api.post.mockResolvedValue({ data: { detail: "Your email address has been verified. You can now sign in." } });
    render(
      <MemoryRouter initialEntries={["/verify-email#uid=abc&token=secure-token"]}>
        <AccountActionPage mode="verify-email" />
      </MemoryRouter>,
    );

    expect(await screen.findByText(/your email address has been verified/i)).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith("/auth/verify-email/", { uid: "abc", token: "secure-token" });
  });

  it("deduplicates verification requests made by React StrictMode", async () => {
    api.post.mockResolvedValue({ data: { detail: "Your email address has been verified." } });
    render(
      <StrictMode>
        <MemoryRouter initialEntries={["/verify-email#uid=strict&token=single-use"]}>
          <AccountActionPage mode="verify-email" />
        </MemoryRouter>
      </StrictMode>,
    );

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledTimes(1);
    });
    expect(await screen.findByText(/your email address has been verified/i)).toBeInTheDocument();
  });

  it("validates the new password confirmation before submitting a reset token", async () => {
    api.post.mockResolvedValue({ data: { detail: "Your password has been updated. Please sign in again." } });
    render(
      <MemoryRouter initialEntries={["/password-reset/confirm#uid=abc&token=secure-token"]}>
        <AccountActionPage mode="confirm-reset" />
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText("New password"), { target: { value: "a-strong-password-123" } });
    fireEvent.change(screen.getByLabelText("Confirm new password"), { target: { value: "a-different-password" } });
    fireEvent.click(screen.getByRole("button", { name: "Update password" }));
    expect(await screen.findByText("Passwords do not match.")).toBeInTheDocument();
    expect(api.post).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText("Confirm new password"), { target: { value: "a-strong-password-123" } });
    fireEvent.click(screen.getByRole("button", { name: "Update password" }));
    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith("/auth/password-reset/confirm/", {
        uid: "abc",
        token: "secure-token",
        new_password: "a-strong-password-123",
      });
    });
  });
});
