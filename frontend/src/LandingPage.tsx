import { Component, lazy, Suspense, type ReactNode } from "react";
import { motion, useReducedMotion } from "framer-motion";
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  Fingerprint,
  KeyRound,
  LockKeyhole,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Link } from "react-router-dom";

const QuantumScene = lazy(() => import("./QuantumScene"));

const capabilities = [
  {
    icon: KeyRound,
    title: "Post-quantum by design",
    description:
      "A research-led approach to standardized key establishment and digital signatures.",
  },
  {
    icon: LockKeyhole,
    title: "Authenticated protection",
    description:
      "A clear envelope-encryption model separates key establishment from file encryption.",
  },
  {
    icon: Fingerprint,
    title: "Verifiable integrity",
    description:
      "Cryptographic checks are designed to make changes detectable, not merely visible.",
  },
];

const architecture = [
  ["01", "Establish", "Use a standardized key-encapsulation mechanism to establish shared key material."],
  ["02", "Protect", "Derive an encryption key and use authenticated encryption for file contents."],
  ["03", "Verify", "Use digital signatures and content digests to check provenance and integrity."],
];
const currentYear = new Date().getFullYear();

function SceneFallback() {
  return (
    <div
      aria-hidden="true"
      className="absolute inset-0 overflow-hidden rounded-full"
    >
      <div className="absolute inset-[12%] rounded-full border border-blue-300/20" />
      <div className="absolute inset-[22%] rounded-full border border-cyan-200/20" />
      <div className="absolute inset-[31%] rounded-full bg-blue-500/10 blur-3xl" />
      <div className="absolute left-1/2 top-1/2 h-36 w-36 -translate-x-1/2 -translate-y-1/2 rounded-full border border-cyan-100/35 bg-blue-400/10 shadow-[0_0_90px_rgba(70,132,255,0.3)]" />
    </div>
  );
}

function webGLAvailable() {
  try {
    const canvas = document.createElement("canvas");
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext("webgl2") || canvas.getContext("webgl")),
    );
  } catch {
    return false;
  }
}

class SceneErrorBoundary extends Component<
  { children: ReactNode; fallback: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    return this.state.failed ? this.props.fallback : this.props.children;
  }
}

export default function LandingPage() {
  const reducedMotion = useReducedMotion();
  const canRender3D = webGLAvailable();

  return (
    <main className="overflow-hidden bg-[#070a12] text-slate-100">
      <header className="relative z-20 mx-auto flex max-w-7xl items-center justify-between px-5 py-5 sm:px-8">
        <a href="#home" className="flex items-center gap-3" aria-label="QuantumVault home">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-blue-300/20 bg-blue-400/10 text-cyan-200">
            <ShieldCheck size={21} />
          </span>
          <span className="font-display text-lg font-bold tracking-tight">
            Quantum<span className="text-blue-300">Vault</span>
            <span className="ml-2 text-[10px] font-medium tracking-[0.2em] text-slate-500">
              LITE
            </span>
          </span>
        </a>
        <nav className="hidden items-center gap-8 text-sm text-slate-400 md:flex" aria-label="Main navigation">
          <a className="transition hover:text-white" href="#technology">Technology</a>
          <a className="transition hover:text-white" href="#architecture">Architecture</a>
          <a className="transition hover:text-white" href="#about">About</a>
        </nav>
        <Link
          to="/dashboard"
          className="inline-flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-4 py-2.5 text-sm font-medium transition hover:border-blue-300/30 hover:bg-blue-400/10"
        >
          Open dashboard <ArrowUpRight size={16} />
        </Link>
        <Link to="/login" className="sr-only md:not-sr-only md:ml-3 md:text-sm md:text-slate-400 md:hover:text-white">
          Sign in
        </Link>
      </header>

      <section id="home" className="relative mx-auto flex min-h-[calc(100svh-76px)] max-w-7xl items-center px-5 py-16 sm:px-8 lg:py-20">
        <div className="pointer-events-none absolute -left-48 top-0 h-[34rem] w-[34rem] rounded-full bg-blue-600/10 blur-[120px]" />
        <div className="relative z-10 grid w-full items-center gap-10 lg:grid-cols-[1.02fr_0.98fr]">
          <motion.div
            initial={reducedMotion ? false : { opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.65 }}
          >
            <div className="mb-7 inline-flex items-center gap-2 rounded-full border border-cyan-300/15 bg-cyan-300/[0.06] px-3.5 py-2 text-xs text-cyan-100/90">
              <Sparkles size={14} />
              A research prototype for the quantum era
            </div>
            <h1 className="max-w-3xl font-display text-4xl font-semibold leading-[1.08] tracking-[-0.04em] sm:text-6xl lg:text-7xl">
              File security,{" "}
              <span className="text-gradient">ready for what comes next.</span>
            </h1>
            <p className="mt-7 max-w-xl text-base leading-7 text-slate-400 sm:text-lg">
              Explore a transparent approach to post-quantum key establishment,
              authenticated file protection, and integrity verification.
            </p>
            <div className="mt-9 flex flex-wrap items-center gap-3">
              <a
                href="#technology"
                className="inline-flex items-center gap-2 rounded-xl bg-blue-500 px-5 py-3 text-sm font-semibold shadow-lg shadow-blue-500/20 transition hover:bg-blue-400"
              >
                Explore the approach <ArrowRight size={17} />
              </a>
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 rounded-xl border border-white/10 px-5 py-3 text-sm font-semibold text-slate-300 transition hover:border-white/20 hover:text-white"
              >
                View dashboard <ArrowUpRight size={16} />
              </Link>
            </div>
            <p className="mt-6 max-w-lg text-xs leading-5 text-slate-600">
              Academic research prototype. Cryptographic operations and
              operational status depend on configured backend services.
            </p>
          </motion.div>

          <div className="relative mx-auto aspect-square w-full max-w-[34rem]">
            <div className="absolute inset-[6%] rounded-full bg-blue-500/10 blur-[70px]" />
            <SceneFallback />
            {canRender3D && (
              <SceneErrorBoundary fallback={<SceneFallback />}>
                <Suspense fallback={<SceneFallback />}>
                  <QuantumScene reducedMotion={Boolean(reducedMotion)} />
                </Suspense>
              </SceneErrorBoundary>
            )}
            <div className="absolute bottom-[13%] left-[5%] rounded-2xl border border-white/10 bg-[#0b1220]/80 px-4 py-3 shadow-2xl backdrop-blur-xl">
              <p className="text-[10px] uppercase tracking-[0.18em] text-slate-500">Key establishment</p>
              <p className="mt-1 font-display text-sm font-semibold text-cyan-100">ML-KEM · FIPS 203</p>
            </div>
            <div className="absolute right-[3%] top-[15%] rounded-2xl border border-white/10 bg-[#0b1220]/80 px-4 py-3 shadow-2xl backdrop-blur-xl">
              <p className="text-[10px] uppercase tracking-[0.18em] text-slate-500">Digital signatures</p>
              <p className="mt-1 font-display text-sm font-semibold text-blue-100">ML-DSA · FIPS 204</p>
            </div>
          </div>
        </div>
        <a href="#technology" aria-label="Scroll to technology" className="absolute bottom-7 left-1/2 hidden -translate-x-1/2 text-slate-500 transition hover:text-white sm:block">
          <ArrowDown size={18} />
        </a>
      </section>

      <section id="technology" className="border-y border-white/[0.06] bg-white/[0.015] px-5 py-24 sm:px-8">
        <div className="mx-auto max-w-7xl">
          <motion.div
            initial={reducedMotion ? false : { opacity: 0, y: 16 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.3 }}
            transition={{ duration: 0.5 }}
            className="max-w-2xl"
          >
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-blue-300">Technology</p>
            <h2 className="mt-4 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
              Built around clear cryptographic roles.
            </h2>
            <p className="mt-4 leading-7 text-slate-400">
              Each primitive has a specific job. Key encapsulation establishes
              shared material; authenticated encryption protects file data;
              signatures support provenance checks.
            </p>
          </motion.div>
          <div className="mt-12 grid gap-4 md:grid-cols-3">
            {capabilities.map(({ icon: Icon, title, description }, index) => (
              <motion.article
                key={title}
                initial={reducedMotion ? false : { opacity: 0, y: 18 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.2 }}
                transition={{ duration: 0.45, delay: reducedMotion ? 0 : index * 0.08 }}
                className="glass-panel rounded-2xl p-6"
              >
                <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-blue-400/10 text-cyan-200">
                  <Icon size={20} />
                </span>
                <h3 className="mt-6 font-display text-lg font-semibold">{title}</h3>
                <p className="mt-3 text-sm leading-6 text-slate-400">{description}</p>
              </motion.article>
            ))}
          </div>
        </div>
      </section>

      <section id="architecture" className="mx-auto max-w-7xl px-5 py-24 sm:px-8">
        <div className="grid gap-12 lg:grid-cols-[0.8fr_1.2fr]">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">Security architecture</p>
            <h2 className="mt-4 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
              A workflow that stays understandable.
            </h2>
            <p className="mt-4 max-w-md leading-7 text-slate-400">
              The design keeps key establishment, content encryption, and
              verification separate so each step can be reviewed and tested.
            </p>
          </div>
          <div className="space-y-3">
            {architecture.map(([number, title, description]) => (
              <article key={number} className="flex gap-5 rounded-2xl border border-white/[0.07] bg-white/[0.025] p-5 sm:p-6">
                <span className="font-display text-sm text-blue-300">{number}</span>
                <div>
                  <h3 className="font-display font-semibold">{title}</h3>
                  <p className="mt-2 text-sm leading-6 text-slate-400">{description}</p>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section id="about" className="px-5 pb-24 sm:px-8">
        <div className="mx-auto max-w-7xl overflow-hidden rounded-3xl border border-blue-300/15 bg-gradient-to-br from-blue-500/15 via-[#111a2b] to-violet-500/10 p-8 sm:p-12">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-100">QuantumVault Lite</p>
            <h2 className="mt-4 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
              Research with transparency at its core.
            </h2>
            <p className="mt-4 leading-7 text-slate-300/80">
              Explore the existing workspace dashboard while the platform’s
              backend capabilities are developed and validated.
            </p>
            <Link to="/dashboard" className="mt-7 inline-flex items-center gap-2 rounded-xl bg-white px-5 py-3 text-sm font-semibold text-[#0b1120] transition hover:bg-blue-50">
              Open the dashboard <ArrowRight size={17} />
            </Link>
          </div>
        </div>
      </section>

      <footer className="border-t border-white/[0.07] px-5 py-7 sm:px-8">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 text-xs text-slate-500">
          <span>© {currentYear} QuantumVault Lite · Academic research prototype</span>
          <span className="flex items-center gap-2"><ShieldCheck size={14} /> Designed for verifiable security workflows</span>
        </div>
      </footer>
    </main>
  );
}
