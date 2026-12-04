import { useState } from "react";
import type { ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Activity,
  ArrowUpRight,
  BadgeCheck,
  Database,
  FileLock2,
  Fingerprint,
  Gauge,
  LayoutDashboard,
  LockKeyhole,
  LogOut,
  Menu,
  Network,
  Settings,
  ShieldCheck,
  ShieldEllipsis,
  Sparkles,
  X,
  Zap,
} from "lucide-react";
import { useAuth } from "./authState";

const stats = [
  {
    label: "Protected files",
    value: "1,284",
    change: "+12.8%",
    icon: FileLock2,
  },
  {
    label: "Encryption operations",
    value: "3,892",
    change: "+8.4%",
    icon: LockKeyhole,
  },
  {
    label: "Verified signatures",
    value: "3,876",
    change: "+99.6%",
    icon: BadgeCheck,
  },
  {
    label: "System integrity",
    value: "100%",
    change: "Operational",
    icon: Activity,
  },
];

const activities = [
  {
    name: "Project_Research.pdf",
    action: "File protected",
    profile: "Confidential",
    time: "2 minutes ago",
    status: "Protected",
  },
  {
    name: "Network_Report.docx",
    action: "Signature verified",
    profile: "Internal",
    time: "18 minutes ago",
    status: "Verified",
  },
  {
    name: "Security_Notes.txt",
    action: "File protected",
    profile: "Public",
    time: "42 minutes ago",
    status: "Protected",
  },
];

const navigation = [
  { name: "Overview", href: "/dashboard", icon: LayoutDashboard },
  { name: "File Protection", href: "/upload", icon: FileLock2 },
  { name: "Cryptographic Flow", href: "/cryptography", icon: Network },
  { name: "Verification", href: "/verification", icon: ShieldCheck },
  { name: "Evidence", href: "/evidence", icon: Fingerprint },
  { name: "Analytics", href: "/analytics", icon: Gauge },
  { name: "Settings", href: "/settings", icon: Settings },
];

export function WorkspaceSidebar({
  mobileOpen = false,
  onClose,
}: {
  mobileOpen?: boolean;
  onClose?: () => void;
}) {
  const { pathname } = useLocation();
  const { user, logout } = useAuth();

  const content = (
    <div className="flex h-full flex-col p-5">
      <div className="mb-8 flex items-center justify-between">
        <Link to="/dashboard" onClick={onClose} className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-500/15 text-blue-300">
            <ShieldEllipsis size={23} />
          </div>
          <div>
            <h1 className="font-display text-lg font-bold tracking-tight">
              Quantum<span className="text-blue-400">Vault</span>
            </h1>
            <p className="text-[10px] tracking-[0.25em] text-slate-500">
              LITE SECURITY
            </p>
          </div>
        </Link>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            className="lg:hidden rounded-lg p-1.5 text-slate-400 hover:text-white hover:bg-white/[0.06]"
            aria-label="Close menu"
          >
            <X size={20} />
          </button>
        )}
      </div>

      <p className="mb-3 px-3 text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-600">
        Workspace
      </p>

      <nav className="space-y-1.5 flex-1">
        {navigation.map((item) => {
          const active = pathname === item.href;
          const Icon = item.icon;
          return (
            <Link
              key={item.name}
              to={item.href}
              onClick={onClose}
              className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition ${
                active
                  ? "border border-blue-400/20 bg-blue-500/10 text-blue-300 font-medium"
                  : "text-slate-400 hover:bg-white/[0.04] hover:text-white"
              }`}
            >
              <Icon size={18} />
              {item.name}
            </Link>
          );
        })}
      </nav>

      <div className="mt-auto space-y-3 pt-4 border-t border-white/[0.07]">
        {user && (
          <div className="flex items-center justify-between gap-2 px-2 py-1">
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-medium text-slate-200">
                {user.name || user.email}
              </p>
              <p className="truncate text-[10px] text-slate-500">{user.email}</p>
            </div>
            <button
              type="button"
              onClick={() => void logout()}
              title="Sign out"
              className="rounded-lg p-2 text-slate-400 hover:bg-rose-500/10 hover:text-rose-300"
            >
              <LogOut size={16} />
            </button>
          </div>
        )}

        <div className="rounded-2xl border border-blue-400/15 bg-blue-500/[0.07] p-4">
          <Sparkles className="mb-2 text-blue-300" size={18} />
          <p className="text-xs font-semibold text-slate-200">Quantum-ready security</p>
          <p className="mt-1 text-[11px] leading-4 text-slate-400">
            ML-KEM-768 & ML-DSA-65 post-quantum protection.
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden lg:flex w-64 shrink-0 flex-col border-r border-white/[0.07] bg-[#090e19]/80 min-h-screen">
        {content}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/60 backdrop-blur-sm"
            onClick={onClose}
          />
          <div className="relative flex w-64 flex-col bg-[#090e19] shadow-2xl">
            {content}
          </div>
        </div>
      )}
    </>
  );
}

function Header({
  onOpenMenu,
  title = "Security Overview",
  subtitle = "Workspace / Overview",
}: {
  onOpenMenu?: () => void;
  title?: string;
  subtitle?: string;
}) {
  const { user, logout } = useAuth();

  return (
    <header className="flex flex-wrap items-center justify-between gap-4 border-b border-white/[0.07] px-5 py-4 sm:px-8">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenMenu}
          className="lg:hidden rounded-lg border border-white/10 p-2 text-slate-400 hover:text-white hover:bg-white/[0.04]"
          aria-label="Open navigation"
        >
          <Menu size={18} />
        </button>
        <div>
          <p className="text-xs text-slate-500">{subtitle}</p>
          <h2 className="mt-0.5 font-display text-xl font-semibold">{title}</h2>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <div className="hidden sm:flex items-center gap-2 rounded-full border border-emerald-400/20 bg-emerald-400/[0.07] px-3 py-1.5 text-xs text-emerald-300">
          <span className="h-2 w-2 rounded-full bg-emerald-400" />
          System operational
        </div>

        {user && (
          <div className="flex items-center gap-2">
            <Link
              to="/settings"
              className="flex h-9 items-center gap-2 rounded-full border border-white/10 bg-white/[0.06] px-3 text-xs font-medium text-slate-200 hover:bg-white/10 transition"
            >
              <span className="flex h-6 w-6 items-center justify-center rounded-full bg-blue-500/20 text-xs font-semibold text-blue-300">
                {(user.name || user.email || "U")[0].toUpperCase()}
              </span>
              <span className="max-w-28 truncate hidden md:inline">
                {user.name || user.email}
              </span>
            </Link>
            <button
              type="button"
              onClick={() => void logout()}
              title="Sign out"
              className="flex h-9 w-9 items-center justify-center rounded-full border border-white/10 bg-white/[0.06] text-slate-400 hover:bg-rose-500/10 hover:text-rose-300 transition"
            >
              <LogOut size={15} />
            </button>
          </div>
        )}
      </div>
    </header>
  );
}

// WorkspacePage: shared layout used by all protected workspace module pages.
export function WorkspacePage({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children: ReactNode;
}) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="flex min-h-screen bg-[#070a12] text-slate-100">
      <WorkspaceSidebar
        mobileOpen={mobileMenuOpen}
        onClose={() => setMobileMenuOpen(false)}
      />
      <main className="min-w-0 flex-1 overflow-y-auto">
        <Header
          onOpenMenu={() => setMobileMenuOpen(true)}
          title={title}
          subtitle="Workspace"
        />
        <div className="border-b border-white/[0.07] bg-white/[0.01] px-5 py-4 sm:px-8">
          <p className="text-sm leading-6 text-slate-400">{description}</p>
        </div>
        <div className="mx-auto max-w-[1400px] space-y-6 p-5 sm:p-8">{children}</div>
      </main>
    </div>
  );
}

function StatCard({
  item,
  index,
}: {
  item: (typeof stats)[number];
  index: number;
}) {
  const Icon = item.icon;

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, delay: index * 0.1 }}
      className="glass-panel rounded-2xl p-5 transition hover:border-blue-400/30"
    >
      <div className="flex items-center justify-between">
        <div className="rounded-xl bg-blue-500/10 p-3 text-blue-300">
          <Icon size={20} />
        </div>
        <ArrowUpRight size={17} className="text-emerald-400" />
      </div>

      <p className="mt-6 text-sm text-slate-400">{item.label}</p>
      <div className="mt-2 flex flex-wrap items-end justify-between gap-2">
        <h3 className="font-display text-3xl font-bold">{item.value}</h3>
        <span className="text-xs text-emerald-400">{item.change}</span>
      </div>
    </motion.div>
  );
}

function SecurityCore() {
  return (
    <div className="glass-panel relative flex min-h-[290px] flex-col items-center justify-center overflow-hidden rounded-2xl p-6">
      <div className="absolute h-52 w-52 rounded-full bg-blue-500/10 blur-3xl" />

      <motion.div
        animate={{ rotate: 360 }}
        transition={{ duration: 30, repeat: Infinity, ease: "linear" }}
        className="absolute h-52 w-52 rounded-full border border-dashed border-blue-400/30"
      />

      <motion.div
        animate={{ rotate: -360 }}
        transition={{ duration: 22, repeat: Infinity, ease: "linear" }}
        className="absolute h-40 w-40 rounded-full border border-cyan-300/20"
      />

      <div className="relative z-10 flex h-24 w-24 items-center justify-center rounded-3xl border border-blue-300/30 bg-blue-500/10 text-blue-300 shadow-[0_0_60px_rgba(82,119,255,0.2)]">
        <Fingerprint size={48} strokeWidth={1.2} />
      </div>

      <h3 className="relative z-10 mt-7 font-display text-lg font-semibold">
        Q-RAFP Security Core
      </h3>
      <p className="relative z-10 mt-2 text-center text-xs text-slate-400">
        Risk-adaptive cryptographic profile engine
      </p>
      <span className="relative z-10 mt-4 rounded-full border border-emerald-400/20 bg-emerald-400/[0.07] px-3 py-1 text-[10px] text-emerald-300">
        Prototype interface
      </span>
    </div>
  );
}

function ProfileCard() {
  const profiles = [
    { name: "Public", algorithm: "ML-KEM-512 · ML-DSA-44", width: "35%" },
    { name: "Internal", algorithm: "ML-KEM-768 · ML-DSA-65", width: "65%" },
    { name: "Confidential", algorithm: "ML-KEM-1024 · ML-DSA-87", width: "90%" },
  ];

  return (
    <div className="glass-panel rounded-2xl p-6">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="font-display font-semibold">Protection profiles</h3>
          <p className="mt-1 text-xs text-slate-500">
            Illustrative profile distribution
          </p>
        </div>
        <Database className="text-blue-300" size={20} />
      </div>

      <div className="mt-7 space-y-6">
        {profiles.map((profile) => (
          <div key={profile.name}>
            <div className="mb-2 flex justify-between gap-2 text-xs">
              <span className="text-slate-200">{profile.name}</span>
              <span className="text-slate-500">{profile.algorithm}</span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-white/[0.06]">
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: profile.width }}
                transition={{ duration: 1.1 }}
                className="h-full rounded-full bg-gradient-to-r from-blue-500 to-cyan-300"
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function ActivityTable() {
  return (
    <div className="glass-panel overflow-hidden rounded-2xl">
      <div className="flex items-center justify-between border-b border-white/[0.07] p-5">
        <div>
          <h3 className="font-display font-semibold">Recent activity</h3>
          <p className="mt-1 text-xs text-slate-500">
            Sample interface data — not real operations
          </p>
        </div>
        <Link to="/upload" className="text-xs text-blue-300 hover:text-blue-200">
          View all
        </Link>
      </div>

      <div className="divide-y divide-white/[0.05]">
        {activities.map((activity) => (
          <div
            key={activity.name}
            className="flex flex-wrap items-center justify-between gap-4 p-5"
          >
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-blue-500/10 p-3 text-blue-300">
                <FileLock2 size={18} />
              </div>
              <div>
                <p className="text-sm font-medium">{activity.name}</p>
                <p className="mt-1 text-xs text-slate-500">
                  {activity.action} · {activity.time}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-3">
              <span className="rounded-full bg-white/[0.05] px-3 py-1 text-[10px] text-slate-400">
                {activity.profile}
              </span>
              <span className="text-xs text-emerald-300">
                {activity.status}
              </span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function App() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="flex min-h-screen bg-[#070a12] text-slate-100">
      <WorkspaceSidebar
        mobileOpen={mobileMenuOpen}
        onClose={() => setMobileMenuOpen(false)}
      />

      <main className="min-w-0 flex-1 overflow-y-auto">
        <Header onOpenMenu={() => setMobileMenuOpen(true)} />

        <div className="mx-auto max-w-[1500px] space-y-7 p-5 sm:p-8">
          <motion.section
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            className="relative overflow-hidden rounded-3xl border border-blue-400/15 bg-gradient-to-r from-[#14244a] via-[#111b32] to-[#111426] p-7 sm:p-9"
          >
            <div className="absolute -right-10 -top-20 h-64 w-64 rounded-full bg-blue-500/20 blur-3xl" />

            <div className="relative z-10 max-w-2xl">
              <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-blue-300/20 bg-blue-300/[0.08] px-3 py-1.5 text-xs text-blue-200">
                <Zap size={14} />
                Quantum-ready file protection
              </div>

              <h1 className="font-display text-3xl font-bold leading-tight sm:text-4xl">
                Secure your files for the{" "}
                <span className="text-gradient">quantum era.</span>
              </h1>

              <p className="mt-4 max-w-xl text-sm leading-7 text-slate-300">
                An adaptive file protection platform combining post-quantum
                key encapsulation, digital signatures and authenticated
                encryption.
              </p>

              <Link
                to="/upload"
                className="mt-7 inline-flex items-center gap-2 rounded-xl bg-blue-500 px-5 py-3 text-sm font-semibold shadow-lg shadow-blue-500/20 transition hover:bg-blue-400"
              >
                Explore protection
                <ArrowUpRight size={17} />
              </Link>
            </div>
          </motion.section>

          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {stats.map((item, index) => (
              <StatCard key={item.label} item={item} index={index} />
            ))}
          </section>

          <section className="grid gap-5 xl:grid-cols-2">
            <SecurityCore />
            <ProfileCard />
          </section>

          <ActivityTable />

          <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.07] py-5 text-xs text-slate-600">
            <span>QuantumVault Lite · Academic research prototype</span>
            <span className="flex items-center gap-2">
              <ShieldCheck size={14} />
              Security-first design
            </span>
          </footer>
        </div>
      </main>
    </div>
  );
}
