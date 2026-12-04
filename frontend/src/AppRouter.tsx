import { lazy, Suspense } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import type { ReactNode } from "react";
import App from "./App";
import { AuthPage, ToastProvider } from "./ModulePages";
import { AuthProvider } from "./AuthContext";
import { useAuth } from "./authState";

const LandingPage = lazy(() => import("./LandingPage"));
const UploadPage = lazy(() =>
  import("./WorkspaceModules").then((module) => ({ default: module.UploadPage })),
);
const CryptographyPage = lazy(() =>
  import("./WorkspaceModules").then((module) => ({ default: module.CryptographyPage })),
);
const VerificationPage = lazy(() =>
  import("./WorkspaceModules").then((module) => ({ default: module.VerificationPage })),
);
const EvidencePage = lazy(() =>
  import("./WorkspaceModules").then((module) => ({ default: module.EvidencePage })),
);
const AnalyticsPage = lazy(() =>
  import("./WorkspaceModules").then((module) => ({ default: module.AnalyticsPage })),
);
const SettingsPage = lazy(() =>
  import("./WorkspaceModules").then((module) => ({ default: module.SettingsPage })),
);

function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, loading, error } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div role="status" aria-label="Checking session" className="flex min-h-screen items-center justify-center bg-[#070a12] text-sm text-slate-400">
        Checking your session…
      </div>
    );
  }
  if (error) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#070a12] px-5 text-slate-100">
        <p role="alert" className="max-w-lg rounded-xl border border-rose-300/20 bg-rose-300/[0.05] p-5 text-sm leading-6 text-rose-200">
          Unable to validate your session: {error}
        </p>
      </main>
    );
  }
  if (!user) return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  return children;
}

export default function AppRouter() {
  return (
    <AuthProvider>
      <ToastProvider>
        <Suspense fallback={<div role="status" aria-label="Loading page" className="min-h-screen bg-[#070a12]" />}>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<AuthPage />} />
            <Route path="/register" element={<AuthPage />} />
            <Route path="/dashboard" element={<ProtectedRoute><App /></ProtectedRoute>} />
            <Route path="/upload" element={<ProtectedRoute><UploadPage /></ProtectedRoute>} />
            <Route path="/cryptography" element={<ProtectedRoute><CryptographyPage /></ProtectedRoute>} />
            <Route path="/verification" element={<ProtectedRoute><VerificationPage /></ProtectedRoute>} />
            <Route path="/evidence" element={<ProtectedRoute><EvidencePage /></ProtectedRoute>} />
            <Route path="/analytics" element={<ProtectedRoute><AnalyticsPage /></ProtectedRoute>} />
            <Route path="/settings" element={<ProtectedRoute><SettingsPage /></ProtectedRoute>} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </ToastProvider>
    </AuthProvider>
  );
}
