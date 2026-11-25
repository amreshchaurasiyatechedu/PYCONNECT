import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { motion, useReducedMotion } from "framer-motion";
import {
  ArrowRight,
  Eye,
  EyeOff,
  Heart,
  LockKeyhole,
  MessageCircle,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { z } from "zod";
import api, { initializeCsrf } from "../api/client.js";
import { useAuthStore } from "../store/auth.js";

const registerSchema = z.object({
  email: z.string().email("Enter a valid email address."),
  username: z.string().min(3, "Use at least 3 characters.").max(30).regex(/^[A-Za-z0-9_]+$/, "Use letters, numbers, or underscores."),
  password: z.string().min(12, "Use at least 12 characters."),
});
const loginSchema = z.object({
  identifier: z.string().trim().min(1, "Enter your email or username."),
  password: z.string().min(12, "Use at least 12 characters."),
});

export default function AuthPage({ mode }) {
  const registering = mode === "register";
  const location = useLocation();
  const navigate = useNavigate();
  const reduceMotion = useReducedMotion();
  const [serverError, setServerError] = useState("");
  const [supportMessage, setSupportMessage] = useState("");
  const [registrationEmail, setRegistrationEmail] = useState("");
  const [canResendVerification, setCanResendVerification] = useState(false);
  const [resendingVerification, setResendingVerification] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(false);
  const setAccessToken = useAuthStore((state) => state.setAccessToken);
  const setProfile = useAuthStore((state) => state.setProfile);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm({
    resolver: zodResolver(registering ? registerSchema : loginSchema),
    defaultValues: { email: "", identifier: "", username: "", password: "" },
  });

  async function submit(values) {
    setServerError("");
    setSupportMessage("");
    setCanResendVerification(false);
    if (!registering) setRegistrationEmail("");
    try {
      await initializeCsrf();
      if (registering) {
        setRegistrationEmail(values.email);
        const { data } = await api.post("/auth/register/", values);
        setSupportMessage(data.detail || "Your account was created. Check your email after configuring a delivery provider.");
        return;
      }
      const { data } = await api.post("/auth/login/", {
        identifier: registering ? values.email : values.identifier,
        password: values.password,
        remember_me: !registering && rememberMe,
      });
      setAccessToken(data.access);
      const profile = await api.get("/auth/me/");
      setProfile(profile.data);
      const returnTo = location.state?.from;
      navigate(returnTo ? `${returnTo.pathname}${returnTo.search}${returnTo.hash}` : "/", { replace: true });
    } catch (error) {
      const data = error.response?.data;
      if (data?.code === "email_unverified") {
        setCanResendVerification(true);
        if (!registering && values.identifier.includes("@")) {
          setRegistrationEmail(values.identifier.trim());
        }
        setServerError(data.detail);
        return;
      }
      const firstMessage = data && Object.values(data).flat().find((value) => typeof value === "string");
      setServerError(firstMessage || "We couldn't sign you in. Check your details and try again.");
    }
  }

  async function resendVerification() {
    setServerError("");
    setSupportMessage("");
    setResendingVerification(true);
    try {
      await initializeCsrf();
      const { data } = await api.post("/auth/verify-email/resend/", { email: registrationEmail });
      setSupportMessage(data.detail);
    } catch (error) {
      const data = error.response?.data;
      const firstMessage = data && Object.values(data).flat().find((value) => typeof value === "string");
      setServerError(firstMessage || "We couldn't process that request. Please try again shortly.");
    } finally {
      setResendingVerification(false);
    }
  }

  return (
    <main className="auth-shell min-h-screen text-ink">
      <div className="mx-auto grid min-h-screen w-full max-w-[1320px] items-center gap-8 px-5 py-8 sm:px-8 sm:py-12 lg:grid-cols-[1.05fr_.95fr] lg:gap-16 lg:px-14">
        <section className="relative mx-auto w-full max-w-2xl lg:py-10" aria-labelledby="welcome-heading">
          <Link to="/login" className="mb-7 inline-flex items-center gap-3 lg:mb-14">
            <div className="grid h-11 w-11 place-items-center rounded-2xl border border-white/80 bg-white/70 text-ink shadow-sm">
              <ShieldCheck size={23} strokeWidth={2.2} />
            </div>
            <span className="text-xl font-bold tracking-tight text-ink">PyConnect</span>
          </Link>
          <div className="max-w-xl">
            <p className="mb-4 flex items-center gap-2 text-xs font-bold uppercase tracking-[.2em] text-ink/70">
              <Sparkles size={15} className="text-brand-dark" />
              A little more connection
            </p>
            <h1 id="welcome-heading" className="max-w-xl text-[2.7rem] font-semibold leading-[1.03] tracking-[-.055em] sm:text-6xl lg:text-[4.3rem]">
              Find your people.<br />
              <span className="text-brand-dark">Feel at home.</span>
            </h1>
            <p className="mt-5 max-w-md text-base leading-7 text-muted sm:mt-6 sm:text-lg sm:leading-8">
              A thoughtful space to meet your community, share what matters, and choose how you connect.
            </p>
          </div>

          <div className="auth-art relative mx-auto mt-5 h-44 max-w-[30rem] sm:mt-8 sm:h-60 lg:mx-0 lg:mt-8 lg:h-[19rem]" aria-hidden="true">
            <div className="auth-visual-orb left-[6%] top-[15%] h-24 w-24 sm:h-36 sm:w-36" />
            <div className="auth-visual-orb right-[8%] top-[8%] h-14 w-14 bg-[rgba(245,182,158,.43)] sm:h-20 sm:w-20" />
            <div className="auth-illustration-card absolute left-1/2 top-1/2 w-[min(82%,21rem)] -translate-x-1/2 -translate-y-1/2 rotate-[-4deg] rounded-[1.6rem] p-4 sm:rounded-[2rem] sm:p-5">
              <div className="flex items-center justify-between border-b border-white/70 pb-3">
                <div className="flex items-center gap-2.5">
                  <div className="grid h-9 w-9 place-items-center rounded-xl bg-lavender text-ink"><Users size={18} /></div>
                  <div><p className="text-xs font-semibold text-ink">Your circle</p><p className="text-[10px] text-muted">Good conversations, shared interests</p></div>
                </div>
                <span className="grid h-8 w-8 place-items-center rounded-full bg-white/75 text-ink"><Heart size={15} /></span>
              </div>
              <div className="flex items-center gap-3 py-4">
                <div className="flex -space-x-2">
                  <span className="grid h-9 w-9 place-items-center rounded-full border-2 border-white bg-[#8DB9F0] text-[10px] font-bold text-ink">A</span>
                  <span className="grid h-9 w-9 place-items-center rounded-full border-2 border-white bg-[#E9E8F8] text-[10px] font-bold text-ink">M</span>
                  <span className="grid h-9 w-9 place-items-center rounded-full border-2 border-white bg-[#F5B69E] text-[10px] font-bold text-ink">J</span>
                </div>
                <div className="min-w-0 flex-1">
                  <div className="h-2 w-4/5 rounded-full bg-white/90" />
                  <div className="mt-2 h-1.5 w-3/5 rounded-full bg-[#DCE4F0]" />
                </div>
              </div>
              <div className="flex items-center gap-2 rounded-xl border border-white/70 bg-white/55 px-3 py-2.5 text-xs text-muted">
                <MessageCircle size={15} className="text-ink" />
                A good place to say hello.
                <span className="ml-auto h-2 w-2 rounded-full bg-[#8DB9F0]" />
              </div>
            </div>
            <div className="auth-visual-orb bottom-[6%] left-[12%] grid h-11 w-11 place-items-center rounded-2xl bg-white/75 text-ink sm:h-14 sm:w-14">
              <LockKeyhole size={20} />
            </div>
            <div className="auth-visual-orb bottom-[5%] right-[8%] h-16 w-16 bg-[rgba(245,182,158,.4)] sm:h-24 sm:w-24" />
          </div>

          <div className="hidden max-w-md items-center gap-3 rounded-2xl border border-white/70 bg-white/45 p-4 text-sm leading-6 text-muted shadow-sm backdrop-blur-md sm:flex">
            <ShieldCheck className="shrink-0 text-ink" size={20} />
            <span>Practical privacy and safety controls, with you in charge.</span>
          </div>
        </section>

        <motion.section
          initial={reduceMotion ? false : { opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: reduceMotion ? 0 : .45, ease: "easeOut" }}
          className="auth-glass mx-auto w-full max-w-[29rem] rounded-[2rem] p-6 sm:rounded-[2.25rem] sm:p-9 lg:p-10"
          aria-labelledby="auth-heading"
        >
          <div className="mb-7 inline-flex items-center gap-2 rounded-full border border-white/80 bg-white/55 px-3 py-1.5 text-xs font-medium text-muted">
            <span className="h-1.5 w-1.5 rounded-full bg-[#8DB9F0]" />
            {registering ? "Make yourself at home" : "Your space is right here"}
          </div>
          <p className="text-xs font-bold uppercase tracking-[.17em] text-brand-dark">{registering ? "START YOUR CIRCLE" : "WELCOME BACK"}</p>
          <h2 id="auth-heading" className="mt-2 text-[1.8rem] font-semibold tracking-[-.04em] sm:text-3xl">
            {registering ? "Create your account" : "Welcome back"}
          </h2>
          <p className="mt-2 text-sm leading-6 text-muted">
            {registering ? "A few details and you're ready to connect." : "Sign in to pick up where your people are."}
          </p>

          <form onSubmit={handleSubmit(submit)} className="mt-7 space-y-4" noValidate>
            {registering && (
              <Field label="Username" inputId="auth-username" error={errors.username?.message} errorId="auth-username-error">
                <input id="auth-username" autoComplete="username" aria-invalid={Boolean(errors.username)} aria-describedby={errors.username ? "auth-username-error" : undefined} {...register("username")} className="input" placeholder="your_name" />
              </Field>
            )}
            <Field label={registering ? "Email address" : "Email or username"} inputId={registering ? "auth-email" : "auth-identifier"} error={registering ? errors.email?.message : errors.identifier?.message} errorId="auth-identity-error">
              {registering
                ? <input id="auth-email" autoComplete="email" type="email" aria-invalid={Boolean(errors.email)} aria-describedby={errors.email ? "auth-identity-error" : undefined} {...register("email")} className="input" placeholder="you@example.com" />
                : <input id="auth-identifier" autoComplete="username" type="text" autoCapitalize="none" spellCheck="false" aria-invalid={Boolean(errors.identifier)} aria-describedby={errors.identifier ? "auth-identity-error" : undefined} {...register("identifier")} className="input" placeholder="you@example.com or username" />}
            </Field>
            <Field label="Password" inputId="auth-password" error={errors.password?.message} errorId="auth-password-error">
              <div className="relative">
                <input id="auth-password" autoComplete={registering ? "new-password" : "current-password"} type={showPassword ? "text" : "password"} aria-invalid={Boolean(errors.password)} aria-describedby={errors.password ? "auth-password-error" : undefined} {...register("password")} className="input pr-12" placeholder={registering ? "At least 12 characters" : "Enter your password"} />
                <button
                  type="button"
                  className="absolute inset-y-0 right-1 grid w-11 place-items-center rounded-xl text-muted transition hover:bg-lavender hover:text-ink focus-visible:outline"
                  onClick={() => setShowPassword((visible) => !visible)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  aria-pressed={showPassword}
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </Field>

            {!registering && (
              <div className="flex flex-wrap items-center justify-between gap-3 pt-1 text-sm">
                <label className="inline-flex cursor-pointer items-center gap-2.5 text-muted">
                  <input type="checkbox" checked={rememberMe} onChange={(event) => setRememberMe(event.target.checked)} className="h-4 w-4 accent-[#8DB9F0]" />
                  Remember me
                </label>
                <Link
                  className="font-semibold text-ink underline decoration-[#8DB9F0] decoration-2 underline-offset-4 hover:decoration-[#F5B69E]"
                  to="/password-reset"
                >Forgot password?</Link>
              </div>
            )}

            {supportMessage && <p role="status" className="rounded-xl border border-line bg-white/65 px-3 py-2.5 text-xs leading-5 text-muted">{supportMessage}</p>}
            {(registering || canResendVerification) && registrationEmail && (
              <button
                type="button"
                className="w-full rounded-xl border border-line bg-white/65 px-3 py-2.5 text-sm font-semibold text-ink underline decoration-[#8DB9F0] underline-offset-4 disabled:opacity-60"
                disabled={isSubmitting || resendingVerification}
                onClick={resendVerification}
              >
                {resendingVerification ? "Sending verification link..." : "Resend verification link"}
              </button>
            )}
            {canResendVerification && !registrationEmail && (
              <p className="text-sm text-muted">
                Use the email address on your account to request a new link, or{" "}
                <Link className="font-semibold text-ink underline underline-offset-4" to="/register">
                  open registration
                </Link>{" "}
                to resend it.
              </p>
            )}
            {serverError && <p role="alert" className="rounded-xl border border-[#F5B69E] bg-white/75 px-4 py-3 text-sm text-ink">{serverError}</p>}
            <button type="submit" disabled={isSubmitting} className="btn-primary group mt-2 min-h-12 w-full rounded-2xl !px-5 shadow-[0_10px_24px_rgba(87,122,166,.18)]">
              {isSubmitting
                ? <><span className="h-4 w-4 animate-spin rounded-full border-2 border-ink/25 border-t-ink" aria-hidden="true" /> {registering ? "Creating your account..." : "Signing you in..."}</>
                : <>{registering ? "Create account" : "Sign in"}<ArrowRight size={17} className="transition-transform group-hover:translate-x-0.5" /></>}
            </button>
          </form>

          <div className="my-6 flex items-center gap-3" aria-hidden="true">
            <span className="h-px flex-1 bg-line" />
            <span className="text-[10px] font-semibold uppercase tracking-[.14em] text-muted">A more thoughtful way to connect</span>
            <span className="h-px flex-1 bg-line" />
          </div>
          <p className="text-center text-sm text-muted">
            {registering ? "Already have an account?" : "New to PyConnect?"}{" "}
            <Link className="font-semibold text-ink underline decoration-[#8DB9F0] decoration-2 underline-offset-4 hover:decoration-[#F5B69E]" to={registering ? "/login" : "/register"}>
              {registering ? "Sign in" : "Create an account"}
            </Link>
          </p>
          <p className="mt-6 border-t border-white/70 pt-4 text-center text-xs leading-5 text-muted">
            PyConnect offers practical safety tools, but no online service can guarantee everyone's safety.
          </p>
          <div className="mt-3 flex justify-center gap-4 text-[11px] text-muted">
            <details className="max-w-full">
              <summary className="cursor-pointer underline decoration-[#8DB9F0] underline-offset-4">Privacy</summary>
              <p className="mt-2 max-w-xs text-center leading-5">Refresh sessions use HttpOnly cookies; access tokens remain in memory. Profile visibility and blocking are in your control.</p>
            </details>
            <details className="max-w-full">
              <summary className="cursor-pointer underline decoration-[#8DB9F0] underline-offset-4">Terms</summary>
              <p className="mt-2 max-w-xs text-center leading-5">Use PyConnect respectfully. Blocking and reporting help manage interactions, but cannot guarantee safety.</p>
            </details>
          </div>
        </motion.section>
      </div>
    </main>
  );
}

function Field({ label, inputId, error, errorId, children }) {
  return (
    <div className="block">
    <label htmlFor={inputId} className="mb-2 block text-sm font-medium text-ink">{label}</label>
      {children}
      {error && <span id={errorId} className="mt-1.5 block text-xs text-ink" role="alert">{error}</span>}
    </div>
  );
}
