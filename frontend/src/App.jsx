import { lazy, Suspense, useEffect, useState } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import {
  clearRefreshSessionHint,
  default as api,
  getRefreshSessionHint,
  initializeCsrf,
  refreshAccessToken,
  setRefreshSessionHint,
} from "./api/client.js";
import { useAuthStore } from "./store/auth.js";

const AuthPage = lazy(() => import("./components/AuthPage.jsx"));
const AccountActionPage = lazy(() => import("./components/AccountActionPage.jsx"));
const Workspace = lazy(() => import("./components/Workspace.jsx"));

let sessionRestoreRequest;

function restoreSession() {
  const hint = getRefreshSessionHint();
  if (hint === false) return Promise.resolve(null);
  if (!sessionRestoreRequest) {
    sessionRestoreRequest = (async () => {
      if (hint === null) {
        const csrf = await initializeCsrf();
        if (!csrf.hasRefreshSession) {
          setRefreshSessionHint(false);
          return null;
        }
        setRefreshSessionHint(true);
      }
      const accessToken = await refreshAccessToken();
      const { data: profile } = await api.get("/auth/me/");
      return { accessToken, profile };
    })()
      .finally(() => {
        sessionRestoreRequest = undefined;
      });
  }
  return sessionRestoreRequest;
}

export default function App() {
  const [bootError, setBootError] = useState("");
  const { accessToken, profile, ready, setAccessToken, setProfile, setReady } = useAuthStore();
  const location = useLocation();

  useEffect(() => {
    let active = true;
    async function boot() {
      try {
        const session = await restoreSession();
        if (active && session) {
          setAccessToken(session.accessToken);
          setProfile(session.profile);
        }
      } catch (error) {
        if (!active) return;
        if (error.response?.status === 401) {
          clearRefreshSessionHint();
          useAuthStore.getState().clearSession();
        } else {
          setBootError("PyConnect could not connect to its service. Please try again.");
        }
      } finally {
        if (active) setReady(true);
      }
    }
    boot();
    return () => {
      active = false;
    };
  }, [setAccessToken, setProfile, setReady]);

  if (!ready) {
    return (
      <main className="grid min-h-screen place-items-center bg-canvas">
        <div className="h-10 w-10 animate-spin rounded-full border-4 border-line border-t-brand" aria-label="Loading PyConnect" />
      </main>
    );
  }

  if (bootError) {
    return <main className="grid min-h-screen place-items-center p-6 text-center text-ink"><div><p role="alert">{bootError}</p><button className="btn-primary mt-4" onClick={() => window.location.reload()}>Retry</button></div></main>;
  }

  return (
    <Suspense fallback={<main className="grid min-h-screen place-items-center bg-canvas"><div className="h-10 w-10 animate-spin rounded-full border-4 border-line border-t-brand" aria-label="Loading PyConnect" /></main>}>
      <Routes>
        <Route path="/login" element={accessToken ? <Navigate to="/" replace /> : <AuthPage mode="login" />} />
        <Route path="/register" element={accessToken ? <Navigate to="/" replace /> : <AuthPage mode="register" />} />
        <Route path="/verify-email" element={<AccountActionPage mode="verify-email" />} />
        <Route path="/password-reset" element={<AccountActionPage mode="request-reset" />} />
        <Route path="/password-reset/confirm" element={<AccountActionPage mode="confirm-reset" />} />
        <Route path="/*" element={accessToken && profile ? <Workspace /> : <Navigate to="/login" replace state={{ from: location }} />} />
      </Routes>
    </Suspense>
  );
}
