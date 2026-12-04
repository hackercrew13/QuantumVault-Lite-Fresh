import { createContext, useContext, useEffect, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useLocation } from "react-router-dom";
import {
  ArrowUpRight,
  FileLock2,
  Fingerprint,
  KeyRound,
  Settings2,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { WorkspacePage } from "./App";
import { useAuth } from "./authState";

type ToastContextValue = (message: string) => void;
const ToastContext = createContext<ToastContextValue | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [message, setMessage] = useState("");

  return (
    <ToastContext.Provider value={setMessage}>
      {children}
      {message && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-5 right-5 z-50 flex max-w-sm items-start gap-4 rounded-xl border border-amber-300/20 bg-[#111827] px-4 py-3 text-sm text-slate-100 shadow-2xl"
        >
          <span>{message}</span>
          <button
            type="button"
            className="text-slate-400 hover:text-white"
            aria-label="Dismiss notification"
            onClick={() => setMessage("")}
          >
            ×
          </button>
        </div>
      )}
    </ToastContext.Provider>
  );
}

function useToast() {
  const notify = useContext(ToastContext);
  if (!notify) throw new Error("useToast must be used within ToastProvider");
  return notify;
}

function InfoDialog({ title, description }: { title: string; description: string }) {
  const [open, setOpen] = useState(false);
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="inline-flex items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-xs text-slate-300 transition hover:border-blue-300/30 hover:text-white"
      >
        About this area <ArrowUpRight size={14} />
      </button>
      <dialog
        ref={dialogRef}
        aria-labelledby="module-dialog-title"
        onClose={() => setOpen(false)}
        className="m-auto w-[calc(100%-2rem)] max-w-lg rounded-2xl border border-white/10 bg-[#0d1422] p-0 text-slate-100 shadow-2xl backdrop:bg-black/70"
      >
        <div className="p-6">
          <h2 id="module-dialog-title" className="font-display text-lg font-semibold">
            {title}
          </h2>
          <p className="mt-3 text-sm leading-6 text-slate-400">{description}</p>
          <button
            type="button"
            autoFocus
            onClick={() => setOpen(false)}
            className="mt-6 rounded-lg bg-blue-500 px-4 py-2 text-sm font-medium hover:bg-blue-400"
          >
            Close
          </button>
        </div>
      </dialog>
    </>
  );
}

function EmptyState({ title, detail }: { title: string; detail: string }) {
  return (
    <section className="glass-panel rounded-2xl px-6 py-12 text-center" aria-label="Empty state">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-blue-400/10 text-cyan-200">
        <ShieldCheck size={22} />
      </div>
      <h2 className="mt-4 font-display font-semibold">{title}</h2>
      <p className="mx-auto mt-2 max-w-lg text-sm leading-6 text-slate-400">{detail}</p>
    </section>
  );
}

const moduleContent: Record<
  string,
  { title: string; description: string; icon: typeof FileLock2; emptyTitle: string; emptyDetail: string }
> = {
  "/upload": {
    title: "File protection",
    description: "Submit files for safe validation, integrity hashing, and static analysis.",
    icon: FileLock2,
    emptyTitle: "Upload service is not configured",
    emptyDetail:
      "No files are accepted yet. Upload controls will be enabled when the authenticated backend and validation pipeline are implemented.",
  },
  "/cryptography": {
    title: "Cryptographic operations",
    description: "Review key establishment, authenticated encryption, and digital-signature workflows.",
    icon: KeyRound,
    emptyTitle: "No cryptographic operations",
    emptyDetail:
      "No operations have been performed. This area will report actual results after the standardized crypto service is connected.",
  },
  "/verification": {
    title: "Integrity verification",
    description: "Compare recorded digests and validate digital signatures against stored evidence.",
    icon: ShieldAlert,
    emptyTitle: "No verification records",
    emptyDetail:
      "Verification results will appear here only after a real integrity or signature check has been performed.",
  },
  "/evidence": {
    title: "Evidence management",
    description: "Review file provenance, analysis references, and verification history.",
    icon: Fingerprint,
    emptyTitle: "No evidence records",
    emptyDetail:
      "Evidence storage is not configured yet. Records will be shown here after persistence and ownership checks are implemented.",
  },
  "/analytics": {
    title: "Analytics and reporting",
    description: "Explore database-backed activity and security workflow reports.",
    icon: Settings2,
    emptyTitle: "No analytics available",
    emptyDetail:
      "There is no connected data store yet. No sample or randomly generated statistics are shown.",
  },
  "/settings": {
    title: "Application settings",
    description: "Manage account preferences and security configuration.",
    icon: Settings2,
    emptyTitle: "Settings are not available",
    emptyDetail:
      "Account and security preferences require the authentication and persistence services, which are not connected yet.",
  },
};

export function ModulePage() {
  const { pathname } = useLocation();
  const content = moduleContent[pathname];
  const Icon = content.icon;

  return (
    <WorkspacePage title={content.title} description={content.description}>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3 text-xs text-slate-500">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-white/10 bg-white/[0.03] text-blue-200">
            <Icon size={17} />
          </span>
          Workspace data is not connected
        </div>
        <InfoDialog title={content.title} description={content.description} />
      </div>
      <EmptyState title={content.emptyTitle} detail={content.emptyDetail} />
    </WorkspacePage>
  );
}

export function AuthPage() {
  const { pathname } = useLocation();
  const isRegister = pathname === "/register";
  const notify = useToast();
  const navigate = useNavigate();
  const { authenticate } = useAuth();
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");
    setSubmitting(true);
    const form = new FormData(event.currentTarget);
    const name = form.get("name");
    const email = form.get("email");
    const password = form.get("password");
    if (typeof email !== "string" || typeof password !== "string") {
      setFormError("Enter an email address and password.");
      setSubmitting(false);
      return;
    }
    try {
      await authenticate(isRegister ? "/auth/register" : "/auth/login", {
        ...(typeof name === "string" ? { name } : {}),
        email,
        password,
      });
      navigate("/dashboard", { replace: true });
    } catch (requestError) {
      const message =
        requestError instanceof Error
          ? requestError.message
          : "Authentication request failed.";
      setFormError(message);
      notify(message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#070a12] px-5 py-12 text-slate-100">
      <div className="glass-panel w-full max-w-md rounded-2xl p-7 sm:p-9">
        <Link to="/" className="text-sm text-blue-200 hover:text-white">← QuantumVault Lite</Link>
        <h1 className="mt-7 font-display text-2xl font-semibold">
          {isRegister ? "Create your account" : "Welcome back"}
        </h1>
        <p className="mt-2 text-sm leading-6 text-slate-400">
          {isRegister ? "Register to access the research workspace." : "Sign in to your research workspace."}
        </p>
        <form className="mt-7 space-y-4" onSubmit={handleSubmit}>
          {isRegister && (
            <label className="block text-sm text-slate-300">
              Name
              <input
                autoComplete="name"
                required
                maxLength={100}
                className="mt-2 w-full rounded-xl border border-white/10 bg-black/20 px-4 py-3 text-white outline-none focus:border-blue-300/50"
                name="name"
              />
            </label>
          )}
          <label className="block text-sm text-slate-300">
            {isRegister ? "Email" : "Username or Email"}
            <input
              autoComplete={isRegister ? "email" : "username"}
              required
              type={isRegister ? "email" : "text"}
              maxLength={254}
              className="mt-2 w-full rounded-xl border border-white/10 bg-black/20 px-4 py-3 text-white outline-none focus:border-blue-300/50"
              name="email"
            />
          </label>
          <label className="block text-sm text-slate-300">
            Password
            <input
              autoComplete={isRegister ? "new-password" : "current-password"}
              required
              type="password"
              minLength={isRegister ? 12 : 1}
              className="mt-2 w-full rounded-xl border border-white/10 bg-black/20 px-4 py-3 text-white outline-none focus:border-blue-300/50"
              name="password"
            />
          </label>
          {formError && (
            <p role="alert" className="rounded-lg border border-rose-300/20 bg-rose-300/[0.05] p-3 text-sm text-rose-200">
              {formError}
            </p>
          )}
          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl bg-blue-500 px-4 py-3 text-sm font-semibold text-white transition hover:bg-blue-400 disabled:cursor-wait disabled:opacity-60"
          >
            {submitting ? "Please wait…" : isRegister ? "Create account" : "Sign in"}
          </button>
        </form>
        <p className="mt-6 text-sm text-slate-400">
          {isRegister ? "Already registered?" : "New to QuantumVault?"}{" "}
          <Link className="text-blue-200 hover:text-white" to={isRegister ? "/login" : "/register"}>
            {isRegister ? "Sign in" : "Create an account"}
          </Link>
        </p>
      </div>
    </main>
  );
}
