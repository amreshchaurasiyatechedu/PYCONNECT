import { useEffect, useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowLeft, KeyRound, MailCheck, ShieldCheck } from "lucide-react";
import { useForm } from "react-hook-form";
import { Link, useLocation } from "react-router-dom";
import { z } from "zod";
import api, { initializeCsrf } from "../api/client.js";

const requestResetSchema = z.object({
  email: z.string().email("Enter a valid email address."),
});
const confirmResetSchema = z.object({
  new_password: z.string().min(12, "Use at least 12 characters."),
  confirm_password: z.string().min(1, "Confirm your new password."),
}).refine((values) => values.new_password === values.confirm_password, {
  path: ["confirm_password"],
  message: "Passwords do not match.",
});

const verificationRequests = new Map();

function verifyEmailOnce(uid, token) {
  const key = `${uid}:${token}`;
  const pendingRequest = verificationRequests.get(key);
  if (pendingRequest) return pendingRequest;

  const request = (async () => {
    await initializeCsrf();
    return api.post("/auth/verify-email/", { uid, token });
  })();
  verificationRequests.set(key, request);
  request.then(
    () => verificationRequests.delete(key),
    () => verificationRequests.delete(key),
  );
  return request;
}

const pageContent = {
  "request-reset": {
    icon: MailCheck,
    eyebrow: "ACCOUNT RECOVERY",
    title: "Reset your password",
    description: "Enter the email address linked to your account. If it is eligible, we’ll send a reset link.",
  },
  "confirm-reset": {
    icon: KeyRound,
    eyebrow: "CHOOSE A NEW PASSWORD",
    title: "Make it a strong one",
    description: "Choose a new password with at least 12 characters.",
  },
  "verify-email": {
    icon: ShieldCheck,
    eyebrow: "ONE QUICK CHECK",
    title: "Verify your email",
    description: "We’re checking your secure verification link.",
  },
};

export default function AccountActionPage({ mode }) {
  const location = useLocation();
  const [statusMessage, setStatusMessage] = useState("");
  const [serverError, setServerError] = useState("");
  const [verifying, setVerifying] = useState(mode === "verify-email");
  const linkParams = new URLSearchParams(location.hash.slice(1));
  const uid = linkParams.get("uid") || "";
  const token = linkParams.get("token") || "";
  const content = pageContent[mode];
  const Icon = content.icon;
  const schema = mode === "request-reset" ? requestResetSchema : confirmResetSchema;
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm({
    resolver: zodResolver(schema),
    defaultValues: { email: "", new_password: "", confirm_password: "" },
  });

  useEffect(() => {
    if (mode === "confirm-reset" && (!uid || !token)) {
      setServerError("This password reset link is incomplete. Request a new one and try again.");
      return undefined;
    }
    if (mode !== "verify-email") return undefined;
    let active = true;
    async function verifyEmail() {
      if (!uid || !token) {
        setServerError("This verification link is incomplete. Request a new one and try again.");
        setVerifying(false);
        return;
      }
      try {
        const { data } = await verifyEmailOnce(uid, token);
        if (active) setStatusMessage(data.detail);
      } catch (error) {
        if (active) setServerError(error.response?.data?.detail || "We couldn't verify this link. Request a new one and try again.");
      } finally {
        if (active) setVerifying(false);
      }
    }
    verifyEmail();
    return () => {
      active = false;
    };
  }, [mode, uid, token]);

  async function submit(values) {
    setServerError("");
    setStatusMessage("");
    try {
      await initializeCsrf();
      if (mode === "request-reset") {
        const { data } = await api.post("/auth/password-reset/", { email: values.email });
        setStatusMessage(data.detail);
      } else {
        if (!uid || !token) {
          setServerError("This password reset link is incomplete. Request a new one and try again.");
          return;
        }
        const { data } = await api.post("/auth/password-reset/confirm/", {
          uid,
          token,
          new_password: values.new_password,
        });
        setStatusMessage(data.detail);
      }
    } catch (error) {
      const data = error.response?.data;
      const firstMessage = data && Object.values(data).flat().find((value) => typeof value === "string");
      setServerError(firstMessage || "We couldn't process that request. Please try again shortly.");
    }
  }

  return (
    <main className="auth-shell grid min-h-screen place-items-center px-5 py-10 text-ink">
      <section className="auth-glass w-full max-w-[28rem] rounded-[2rem] p-6 sm:p-9" aria-labelledby="account-action-title">
        <Link to="/login" className="mb-8 inline-flex items-center gap-2 text-sm font-semibold text-muted hover:text-ink">
          <ArrowLeft size={17} aria-hidden="true" />
          Back to sign in
        </Link>
        <div className="mb-5 grid h-12 w-12 place-items-center rounded-2xl border border-white/80 bg-white/70 text-ink shadow-sm">
          <Icon size={23} aria-hidden="true" />
        </div>
        <p className="text-xs font-bold uppercase tracking-[.17em] text-brand-dark">{content.eyebrow}</p>
        <h1 id="account-action-title" className="mt-2 text-3xl font-semibold tracking-[-.04em]">{content.title}</h1>
        <p className="mt-2 text-sm leading-6 text-muted">{content.description}</p>

        {mode === "verify-email" ? (
          <div className="mt-6 space-y-4">
            {verifying && <p role="status" className="rounded-xl border border-line bg-white/65 px-3 py-3 text-sm text-muted">Checking your verification link…</p>}
            {statusMessage && <p role="status" className="rounded-xl border border-line bg-white/65 px-3 py-3 text-sm text-ink">{statusMessage}</p>}
            {serverError && <p role="alert" className="rounded-xl border border-[#F5B69E] bg-white/75 px-3 py-3 text-sm text-ink">{serverError}</p>}
            <p className="text-sm text-muted">
              Need another link? <Link to="/register" className="font-semibold text-ink underline decoration-[#8DB9F0] underline-offset-4">Return to registration</Link>
            </p>
          </div>
        ) : statusMessage ? (
          <div className="mt-6 space-y-4">
            <p role="status" className="rounded-xl border border-line bg-white/65 px-3 py-3 text-sm leading-6 text-ink">{statusMessage}</p>
            {mode === "confirm-reset" && <Link to="/login" className="btn-primary min-h-12 w-full rounded-2xl">Continue to sign in</Link>}
          </div>
        ) : (
          <form onSubmit={handleSubmit(submit)} className="mt-6 space-y-4" noValidate>
            {mode === "request-reset" ? (
              <Field label="Email address" inputId="reset-email" error={errors.email?.message} errorId="reset-email-error">
                <input id="reset-email" type="email" autoComplete="email" aria-invalid={Boolean(errors.email)} aria-describedby={errors.email ? "reset-email-error" : undefined} {...register("email")} className="input" placeholder="you@example.com" />
              </Field>
            ) : (
              <>
                <Field label="New password" inputId="new-password" error={errors.new_password?.message} errorId="new-password-error">
                  <input id="new-password" type="password" autoComplete="new-password" aria-invalid={Boolean(errors.new_password)} aria-describedby={errors.new_password ? "new-password-error" : undefined} {...register("new_password")} className="input" />
                </Field>
                <Field label="Confirm new password" inputId="confirm-password" error={errors.confirm_password?.message} errorId="confirm-password-error">
                  <input id="confirm-password" type="password" autoComplete="new-password" aria-invalid={Boolean(errors.confirm_password)} aria-describedby={errors.confirm_password ? "confirm-password-error" : undefined} {...register("confirm_password")} className="input" />
                </Field>
              </>
            )}
            {serverError && <p role="alert" className="rounded-xl border border-[#F5B69E] bg-white/75 px-3 py-3 text-sm text-ink">{serverError}</p>}
            {mode === "confirm-reset" && (!uid || !token) && (
              <Link to="/password-reset" className="block text-center text-sm font-semibold text-ink underline decoration-[#8DB9F0] underline-offset-4">Request a new reset link</Link>
            )}
            <button type="submit" disabled={isSubmitting || (mode === "confirm-reset" && (!uid || !token))} className="btn-primary min-h-12 w-full rounded-2xl disabled:opacity-60">
              {isSubmitting ? "Please wait..." : mode === "request-reset" ? "Send reset link" : "Update password"}
            </button>
          </form>
        )}
      </section>
    </main>
  );
}

function Field({ label, inputId, error, errorId, children }) {
  return (
    <div>
      <label htmlFor={inputId} className="mb-2 block text-sm font-medium text-ink">{label}</label>
      {children}
      {error && <span id={errorId} className="mt-1.5 block text-xs text-ink" role="alert">{error}</span>}
    </div>
  );
}
