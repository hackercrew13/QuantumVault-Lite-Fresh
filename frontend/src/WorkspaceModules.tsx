import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ChangeEvent, DragEvent, FormEvent } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertCircle,
  ArrowDownToLine,
  FileSearch,
  Fingerprint,
  KeyRound,
  LoaderCircle,
  UploadCloud,
} from "lucide-react";
import { Link } from "react-router-dom";
import { apiRequest, downloadFile } from "./api";
import { WorkspacePage } from "./App";

type Page<T> = { items: T[]; total: number; page: number; page_size: number };
type FileRecord = {
  id: string;
  original_name: string;
  sha256: string;
  size_bytes: number;
  file_type: string;
  status: string;
  created_at: string;
};
type KeyRecord = {
  id: string;
  purpose: "kem" | "signature";
  algorithm: string;
  public_key_pem: string;
  key_version: number;
  created_at: string;
};
type Operation = {
  id: string;
  file_id: string | null;
  key_id: string | null;
  operation_type: string;
  algorithm: string;
  key_version: number;
  file_sha256: string | null;
  result: string;
  created_at: string;
};
type EvidenceRecord = {
  id: string;
  file_id: string;
  original_name: string;
  original_sha256: string;
  current_sha256: string;
  algorithm: string | null;
  signature_status: string;
  verification_timestamp: string;
  result: string;
};

function useResource<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let active = true;
    apiRequest<T>(path)
      .then((response) => {
        if (active) {
          setData(response);
          setError("");
        }
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(requestError instanceof Error ? requestError.message : "Unable to load records.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [path, version]);

  const refresh = useCallback(() => {
    setLoading(true);
    setVersion((value) => value + 1);
  }, []);
  return { data, loading, error, refresh };
}

function Notice({ children, error = false }: { children: React.ReactNode; error?: boolean }) {
  return (
    <div
      role={error ? "alert" : "status"}
      className={`rounded-xl border p-4 text-sm leading-6 ${
        error
          ? "border-rose-300/20 bg-rose-300/[0.05] text-rose-200"
          : "border-blue-300/15 bg-blue-300/[0.04] text-slate-300"
      }`}
    >
      {children}
    </div>
  );
}

function LoadingNotice() {
  return (
    <p role="status" className="flex items-center gap-2 text-sm text-slate-400">
      <LoaderCircle className="animate-spin" size={16} /> Loading workspace data…
    </p>
  );
}

function PageControls({
  page,
  pageSize,
  total,
  change,
}: {
  page: number;
  pageSize: number;
  total: number;
  change: (page: number) => void;
}) {
  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="flex items-center justify-between gap-4 text-xs text-slate-500">
      <span>{total} record{total === 1 ? "" : "s"}</span>
      <div className="flex items-center gap-2">
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => change(page - 1)}
          className="rounded-lg border border-white/10 px-3 py-2 disabled:opacity-40"
        >
          Previous
        </button>
        <span>Page {page} of {pageCount}</span>
        <button
          type="button"
          disabled={page >= pageCount}
          onClick={() => change(page + 1)}
          className="rounded-lg border border-white/10 px-3 py-2 disabled:opacity-40"
        >
          Next
        </button>
      </div>
    </div>
  );
}

function QueryFilters({
  onApply,
  searchLabel = "Search",
}: {
  onApply: (query: { search: string; from: string; to: string }) => void;
  searchLabel?: string;
}) {
  const [search, setSearch] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onApply({ search, from, to });
  }
  return (
    <form onSubmit={submit} className="grid gap-3 rounded-xl border border-white/[0.07] bg-white/[0.02] p-4 sm:grid-cols-[1fr_auto_auto_auto]">
      <label className="text-xs text-slate-400">
        {searchLabel}
        <input
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          maxLength={100}
          className="mt-1.5 w-full rounded-lg border border-white/10 bg-black/20 px-3 py-2 text-sm text-white"
        />
      </label>
      <label className="text-xs text-slate-400">
        From
        <input type="date" value={from} onChange={(event) => setFrom(event.target.value)} className="mt-1.5 rounded-lg border border-white/10 bg-black/20 px-3 py-2 text-sm text-white" />
      </label>
      <label className="text-xs text-slate-400">
        To
        <input type="date" value={to} onChange={(event) => setTo(event.target.value)} className="mt-1.5 rounded-lg border border-white/10 bg-black/20 px-3 py-2 text-sm text-white" />
      </label>
      <button type="submit" className="self-end rounded-lg bg-blue-500 px-4 py-2 text-sm font-medium hover:bg-blue-400">
        Apply
      </button>
    </form>
  );
}

function queryString(params: Record<string, string | number | undefined>) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") query.set(key, String(value));
  });
  return query.toString();
}

function useDownload() {
  const [error, setError] = useState("");
  const download = useCallback(
    async (path: string, filename: string, method: "GET" | "POST" = "GET") => {
      setError("");
      try {
        await downloadFile(path, filename, method);
        return true;
      } catch (requestError) {
        setError(requestError instanceof Error ? requestError.message : "The download failed.");
        return false;
      }
    },
    [],
  );
  return { error, download };
}

function FileTable({
  items,
  onSelect,
}: {
  items: FileRecord[];
  onSelect: (record: FileRecord) => void;
}) {
  if (!items.length) {
    return (
      <div className="rounded-xl border border-dashed border-white/10 p-8 text-center text-sm text-slate-500">
        <FileSearch className="mx-auto mb-3 text-slate-600" size={22} />
        No file records match this filter.
      </div>
    );
  }
  return (
    <div className="overflow-x-auto rounded-xl border border-white/[0.07]">
      <table className="w-full min-w-[640px] text-left text-sm">
        <thead className="bg-white/[0.03] text-xs text-slate-500">
          <tr><th className="px-4 py-3">File</th><th className="px-4 py-3">Type</th><th className="px-4 py-3">SHA-256</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Added</th></tr>
        </thead>
        <tbody className="divide-y divide-white/[0.06]">
          {items.map((item) => (
            <tr key={item.id}>
              <td className="px-4 py-3">
                <button type="button" onClick={() => onSelect(item)} className="font-medium text-blue-200 hover:text-white">
                  {item.original_name}
                </button>
              </td>
              <td className="px-4 py-3 text-slate-300">{item.file_type}</td>
              <td className="max-w-40 truncate px-4 py-3 font-mono text-xs text-slate-500" title={item.sha256}>{item.sha256}</td>
              <td className="px-4 py-3 text-slate-300">{item.status}</td>
              <td className="px-4 py-3 text-xs text-slate-500">{new Date(item.created_at).toLocaleString()}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function UploadPage() {
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");
  const [uploaded, setUploaded] = useState<Record<string, unknown> | null>(null);
  const [search, setSearch] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Record<string, unknown> | null>(null);
  const { error: downloadError, download } = useDownload();
  const params = queryString({ search, date_from: from, date_to: to, page, page_size: 10 });
  const { data, loading, error, refresh } = useResource<Page<FileRecord>>(`/files?${params}`);

  function selectFile(next: File | undefined) {
    setUploadError("");
    setUploaded(null);
    if (!next) return;
    if (next.size > 25 * 1024 * 1024) {
      setFile(null);
      setUploadError("File exceeds the default 25 MiB client limit. The server applies its own limit.");
      return;
    }
    setFile(next);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    selectFile(event.dataTransfer.files[0]);
  }

  async function submitUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file) {
      setUploadError("Choose a file before submitting.");
      return;
    }
    setUploading(true);
    setUploadError("");
    try {
      const body = new FormData();
      body.append("upload", file);
      const result = await apiRequest<Record<string, unknown>>("/files", {
        method: "POST",
        body,
      });
      setUploaded(result);
      setFile(null);
      refresh();
    } catch (requestError) {
      setUploadError(requestError instanceof Error ? requestError.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  }

  async function openDetail(record: FileRecord) {
    try {
      setSelected(await apiRequest<Record<string, unknown>>(`/files/${record.id}`));
    } catch (requestError) {
      setUploadError(requestError instanceof Error ? requestError.message : "Unable to load file details.");
    }
  }

  return (
    <WorkspacePage title="File protection" description="Upload untrusted files for bounded signature validation, SHA-256 hashing, and non-executing static analysis.">
      <form onSubmit={submitUpload} className="glass-panel rounded-2xl p-5 sm:p-7">
        <div
          onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          className={`rounded-xl border border-dashed p-8 text-center transition ${dragging ? "border-cyan-300/60 bg-cyan-300/[0.04]" : "border-white/15"}`}
        >
          <UploadCloud className="mx-auto text-cyan-200" size={28} />
          <p className="mt-3 text-sm font-medium">Drop a sample here or select a file</p>
          <p className="mt-1 text-xs text-slate-500">PDF, TXT, DOCX, ZIP, EXE, DLL, or configured binary · up to 25 MiB by default</p>
          <label htmlFor="file-upload" className="mt-4 inline-flex cursor-pointer rounded-lg border border-white/10 px-4 py-2 text-sm text-blue-100 hover:border-blue-300/30">
            Browse files
          </label>
          <input id="file-upload" className="sr-only" type="file" accept=".pdf,.txt,.docx,.zip,.exe,.dll,.bin,.dat,.sample" onChange={(event: ChangeEvent<HTMLInputElement>) => selectFile(event.target.files?.[0])} />
          {file && <p className="mt-3 text-xs text-cyan-100">{file.name} · {file.size.toLocaleString()} bytes</p>}
        </div>
        {uploadError && <p role="alert" className="mt-4 text-sm text-rose-200">{uploadError}</p>}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <p className="max-w-2xl text-xs leading-5 text-slate-500">Samples are never executed. ZIP paths and resource limits are checked; archive members are not extracted. Static analysis is limited and does not issue malware verdicts.</p>
          <button type="submit" disabled={!file || uploading} className="rounded-xl bg-blue-500 px-4 py-2.5 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-50">
            {uploading ? "Analyzing…" : "Upload and analyze"}
          </button>
        </div>
      </form>

      {uploaded && (
        <section className="rounded-2xl border border-emerald-300/20 bg-emerald-300/[0.04] p-5">
          <h2 className="font-display font-semibold text-emerald-100">Analysis completed</h2>
          <p className="mt-2 break-all font-mono text-xs text-slate-400">SHA-256: {String(uploaded.sha256)}</p>
          <p className="mt-2 text-sm text-slate-300">Verdict: not assessed. Entropy and indicators are informational only.</p>
          <button type="button" onClick={() => void download(`/files/${String(uploaded.id)}/report.pdf`, `analysis-${String(uploaded.id)}.pdf`)} className="mt-4 inline-flex items-center gap-2 text-sm text-cyan-200 hover:text-white">
            <ArrowDownToLine size={15} /> Download analysis report
          </button>
        </section>
      )}

      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-display text-lg font-semibold">Analysis history</h2>
          <button type="button" onClick={() => void download("/analytics/export.csv", "quantumvault-files.csv")} className="text-xs text-blue-200 hover:text-white">Export CSV</button>
        </div>
        {downloadError && <Notice error>{downloadError}</Notice>}
        <QueryFilters searchLabel="Search file name" onApply={(filters) => { setSearch(filters.search); setFrom(filters.from); setTo(filters.to); setPage(1); }} />
        {loading && <LoadingNotice />}
        {error && <Notice error>{error} <button type="button" onClick={refresh} className="ml-2 underline">Retry</button></Notice>}
        {data && (
          <>
            <FileTable items={data.items} onSelect={(record) => void openDetail(record)} />
            <PageControls page={page} pageSize={10} total={data.total} change={setPage} />
          </>
        )}
        {selected && (
          <div className="rounded-xl border border-blue-300/15 bg-blue-300/[0.04] p-5">
            <h3 className="font-display font-semibold">{String(selected.name)}</h3>
            <p className="mt-2 break-all font-mono text-xs text-slate-400">{String(selected.sha256)}</p>
            <pre className="mt-4 max-h-80 overflow-auto whitespace-pre-wrap text-xs text-slate-300">{JSON.stringify(selected.analysis, null, 2)}</pre>
            <button type="button" onClick={() => setSelected(null)} className="mt-3 text-xs text-slate-400 hover:text-white">Close details</button>
          </div>
        )}
      </section>
    </WorkspacePage>
  );
}

export function CryptographyPage() {
  const [keys, setKeys] = useState<KeyRecord[]>([]);
  const [files, setFiles] = useState<FileRecord[]>([]);
  const [operations, setOperations] = useState<Operation[]>([]);
  const [selectedFile, setSelectedFile] = useState("");
  const [kemKey, setKemKey] = useState("");
  const [signKey, setSignKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const { error: downloadError, download } = useDownload();

  const load = useCallback(async () => {
    const [keyResult, fileResult, operationResult] = await Promise.all([
      apiRequest<{ items: KeyRecord[] }>("/crypto/keys"),
      apiRequest<Page<FileRecord>>("/files?page_size=100"),
      apiRequest<Page<Operation>>("/crypto/operations?page_size=100"),
    ]);
    setKeys(keyResult.items);
    setFiles(fileResult.items);
    setOperations(operationResult.items);
  }, []);
  useEffect(() => {
    let active = true;
    Promise.all([
      apiRequest<{ items: KeyRecord[] }>("/crypto/keys"),
      apiRequest<Page<FileRecord>>("/files?page_size=100"),
      apiRequest<Page<Operation>>("/crypto/operations?page_size=100"),
    ])
      .then(([keyResult, fileResult, operationResult]) => {
        if (!active) return;
        setKeys(keyResult.items);
        setFiles(fileResult.items);
        setOperations(operationResult.items);
      })
      .catch((requestError: unknown) => {
        if (active) setError(requestError instanceof Error ? requestError.message : "Unable to load crypto records.");
      });
    return () => {
      active = false;
    };
  }, []);

  async function createKey(purpose: "kem" | "signature") {
    setBusy(true);
    setError("");
    try {
      const key = await apiRequest<KeyRecord>("/crypto/keys", {
        method: "POST",
        body: JSON.stringify({
          purpose,
          algorithm: purpose === "kem" ? "ML-KEM-768" : "ML-DSA-65",
        }),
      });
      await load();
      if (purpose === "kem") setKemKey(key.id);
      else setSignKey(key.id);
      setNotice(`${key.algorithm} key pair generated; the private key was not returned.`);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Key generation failed.");
    } finally {
      setBusy(false);
    }
  }

  async function encrypt() {
    if (!selectedFile || !kemKey) return;
    setBusy(true);
    setError("");
    try {
      const operation = await apiRequest<{ id: string }>("/crypto/encrypt/" + encodeURIComponent(selectedFile) + "?key_id=" + encodeURIComponent(kemKey), { method: "POST" });
      await load();
      setNotice(`File encrypted. Operation ID: ${operation.id}`);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Encryption failed.");
    } finally {
      setBusy(false);
    }
  }

  async function signFile() {
    if (!selectedFile || !signKey) return;
    setBusy(true);
    setError("");
    try {
      const operation = await apiRequest<{ id: string }>("/crypto/sign/" + encodeURIComponent(selectedFile), {
        method: "POST",
        body: JSON.stringify({ key_id: signKey }),
      });
      await load();
      setNotice(`File digest signed. Operation ID: ${operation.id}`);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Signing failed.");
    } finally {
      setBusy(false);
    }
  }

  async function verifySignature(operationId: string) {
    setBusy(true);
    setError("");
    try {
      const result = await apiRequest<{ result: string; evidence_id: string }>(`/crypto/verify/${encodeURIComponent(operationId)}`, { method: "POST" });
      setNotice(`Signature check: ${result.result}. Evidence: ${result.evidence_id}`);
      await load();
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Verification failed.");
    } finally {
      setBusy(false);
    }
  }

  async function decrypt(operation: Operation) {
    setBusy(true);
    setError("");
    try {
      const completed = await download(
        `/crypto/operations/${encodeURIComponent(operation.id)}/decrypt`,
        `decrypted-${operation.file_id ?? operation.id}`,
        "POST",
      );
      if (completed) setNotice("Authenticated decryption completed and the original SHA-256 was checked.");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Decryption failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <WorkspacePage title="Cryptographic operations" description="Perform standardized post-quantum key generation, ML-KEM key establishment, AES-GCM file encryption, and ML-DSA signatures.">
      <div className="flex flex-wrap gap-3">
        <button type="button" disabled={busy} onClick={() => void createKey("kem")} className="inline-flex items-center gap-2 rounded-xl border border-blue-300/20 bg-blue-300/[0.06] px-4 py-3 text-sm text-blue-100 disabled:opacity-50"><KeyRound size={16} /> Generate ML-KEM-768 key</button>
        <button type="button" disabled={busy} onClick={() => void createKey("signature")} className="inline-flex items-center gap-2 rounded-xl border border-cyan-300/20 bg-cyan-300/[0.05] px-4 py-3 text-sm text-cyan-100 disabled:opacity-50"><Fingerprint size={16} /> Generate ML-DSA-65 key</button>
      </div>
      {error && <Notice error>{error}</Notice>}
      {downloadError && <Notice error>{downloadError}</Notice>}
      {notice && <Notice>{notice}</Notice>}
      <section className="glass-panel grid gap-4 rounded-2xl p-5 md:grid-cols-[1fr_1fr_auto_auto]">
        <label className="text-xs text-slate-400">File
          <select value={selectedFile} onChange={(event) => setSelectedFile(event.target.value)} className="mt-2 w-full rounded-lg border border-white/10 bg-[#0b1220] px-3 py-3 text-sm text-white">
            <option value="">Select a file</option>{files.map((file) => <option key={file.id} value={file.id}>{file.original_name}</option>)}
          </select>
        </label>
        <label className="text-xs text-slate-400">ML-KEM key
          <select value={kemKey} onChange={(event) => setKemKey(event.target.value)} className="mt-2 w-full rounded-lg border border-white/10 bg-[#0b1220] px-3 py-3 text-sm text-white">
            <option value="">Select a key</option>{keys.filter((key) => key.purpose === "kem").map((key) => <option key={key.id} value={key.id}>{key.algorithm} · v{key.key_version}</option>)}
          </select>
        </label>
        <button type="button" disabled={!selectedFile || !kemKey || busy} onClick={() => void encrypt()} className="self-end rounded-lg bg-blue-500 px-4 py-3 text-sm font-semibold disabled:opacity-40">Encrypt</button>
        <label className="text-xs text-slate-400">ML-DSA key
          <select value={signKey} onChange={(event) => setSignKey(event.target.value)} className="mt-2 w-full rounded-lg border border-white/10 bg-[#0b1220] px-3 py-3 text-sm text-white">
            <option value="">Select a key</option>{keys.filter((key) => key.purpose === "signature").map((key) => <option key={key.id} value={key.id}>{key.algorithm} · v{key.key_version}</option>)}
          </select>
        </label>
        <button type="button" disabled={!selectedFile || !signKey || busy} onClick={() => void signFile()} className="self-end rounded-lg border border-white/10 px-4 py-3 text-sm font-semibold disabled:opacity-40">Sign digest</button>
      </section>
      <section className="glass-panel space-y-4 rounded-2xl p-5">
        <h2 className="font-display text-lg font-semibold">Operation history</h2>
        {!operations.length ? <p className="text-sm text-slate-500">No cryptographic operations have been recorded.</p> : (
          <div className="space-y-3">
            {operations.map((operation) => (
              <div key={operation.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/[0.07] p-4">
                <div>
                  <p className="text-sm font-medium">{operation.operation_type} · {operation.algorithm}</p>
                  <p className="mt-1 text-xs text-slate-500">Key v{operation.key_version} · {new Date(operation.created_at).toLocaleString()}</p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {operation.operation_type === "encrypt" && <>
                    <button type="button" onClick={() => void download(`/crypto/operations/${operation.id}/ciphertext`, `quantumvault-${operation.id}.qvenc`)} className="text-xs text-cyan-200 hover:text-white">Download encrypted</button>
                    <button type="button" disabled={busy} onClick={() => void decrypt(operation)} className="text-xs text-cyan-200 hover:text-white">Decrypt and verify</button>
                  </>}
                  {operation.operation_type === "sign" && <button type="button" disabled={busy} onClick={() => void verifySignature(operation.id)} className="text-xs text-blue-200 hover:text-white">Verify signature</button>}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </WorkspacePage>
  );
}

export function VerificationPage() {
  const [fileId, setFileId] = useState("");
  const [operationId, setOperationId] = useState("");
  const [result, setResult] = useState<Record<string, string> | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const { data: files } = useResource<Page<FileRecord>>("/files?page_size=100");
  const { data: ops } = useResource<Page<Operation>>("/crypto/operations?page_size=100");

  async function verifyIntegrity() {
    if (!fileId) return;
    setBusy(true);
    setError("");
    try {
      setResult(await apiRequest<Record<string, string>>(`/files/${encodeURIComponent(fileId)}/verify`, { method: "POST" }));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Integrity verification failed.");
    } finally {
      setBusy(false);
    }
  }

  async function verifySignature() {
    if (!operationId) return;
    setBusy(true);
    setError("");
    try {
      setResult(await apiRequest<Record<string, string>>(`/crypto/verify/${encodeURIComponent(operationId)}`, { method: "POST" }));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Signature verification failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <WorkspacePage title="Integrity verification" description="Recompute stored file digests and perform ML-DSA checks against the current content.">
      {error && <Notice error>{error}</Notice>}
      <div className="glass-panel grid gap-5 rounded-2xl p-5 md:grid-cols-2">
        <div className="space-y-3">
          <label className="block text-xs text-slate-400">File integrity
            <select value={fileId} onChange={(event) => setFileId(event.target.value)} className="mt-2 w-full rounded-lg border border-white/10 bg-[#0b1220] px-3 py-3 text-sm text-white">
              <option value="">Select a file</option>{files?.items.map((file) => <option key={file.id} value={file.id}>{file.original_name}</option>)}
            </select>
          </label>
          <button type="button" disabled={!fileId || busy} onClick={() => void verifyIntegrity()} className="rounded-lg bg-blue-500 px-4 py-2.5 text-sm font-semibold disabled:opacity-40">Recompute SHA-256</button>
        </div>
        <div className="space-y-3">
          <label className="block text-xs text-slate-400">Signature
            <select value={operationId} onChange={(event) => setOperationId(event.target.value)} className="mt-2 w-full rounded-lg border border-white/10 bg-[#0b1220] px-3 py-3 text-sm text-white">
              <option value="">Select a signature operation</option>{ops?.items.filter((operation) => operation.operation_type === "sign").map((operation) => <option key={operation.id} value={operation.id}>{operation.id.slice(0, 8)} · {operation.algorithm}</option>)}
            </select>
          </label>
          <button type="button" disabled={!operationId || busy} onClick={() => void verifySignature()} className="rounded-lg border border-white/10 px-4 py-2.5 text-sm font-semibold disabled:opacity-40">Verify ML-DSA signature</button>
        </div>
      </div>
      {busy && <LoadingNotice />}
      {result && (
        <section className="rounded-2xl border border-cyan-300/20 bg-cyan-300/[0.04] p-5">
          <h2 className="font-display font-semibold">Verification result: {result.result}</h2>
          <p className="mt-2 break-all font-mono text-xs text-slate-400">Original: {result.original_sha256}</p>
          <p className="mt-1 break-all font-mono text-xs text-slate-400">Current: {result.current_sha256}</p>
          {result.evidence_id && <Link to="/evidence" className="mt-4 inline-block text-sm text-cyan-200 hover:text-white">Evidence record created →</Link>}
        </section>
      )}
    </WorkspacePage>
  );
}

export function EvidencePage() {
  const [search, setSearch] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<EvidenceRecord | null>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const { error: downloadError, download } = useDownload();
  const params = queryString({ search, date_from: from, date_to: to, page, page_size: 10 });
  const { data, loading, error, refresh } = useResource<Page<EvidenceRecord>>(`/evidence?${params}`);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (selected && !dialog.open) dialog.showModal();
    if (!selected && dialog.open) dialog.close();
  }, [selected]);

  return (
    <WorkspacePage title="Evidence management" description="Review stored integrity and signature-verification results and export individual evidence reports.">
      <QueryFilters searchLabel="Search evidence" onApply={(filters) => { setSearch(filters.search); setFrom(filters.from); setTo(filters.to); setPage(1); setSelected(null); }} />
      {loading && <LoadingNotice />}
      {error && <Notice error>{error} <button type="button" onClick={refresh} className="ml-2 underline">Retry</button></Notice>}
      {data && (
        <>
          {!data.items.length ? <Notice>No evidence records are available for this filter.</Notice> : (
            <div className="space-y-3">
              {data.items.map((item) => (
                <article key={item.id} className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-white/[0.07] bg-white/[0.02] p-4">
                  <div>
                    <h2 className="text-sm font-medium">{item.original_name}</h2>
                    <p className="mt-1 text-xs text-slate-500">{item.result} · {item.signature_status} · {new Date(item.verification_timestamp).toLocaleString()}</p>
                    <p className="mt-1 break-all font-mono text-[10px] text-slate-600">{item.original_sha256}</p>
                  </div>
                  <div className="flex gap-3">
                    <button type="button" onClick={() => setSelected(item)} className="text-xs text-blue-200 hover:text-white">Details</button>
                    <button type="button" onClick={() => void download(`/evidence/${item.id}/report.pdf`, `evidence-${item.id}.pdf`)} className="text-xs text-cyan-200 hover:text-white">PDF report</button>
                  </div>
                </article>
              ))}
            </div>
          )}
          <PageControls page={page} pageSize={10} total={data.total} change={setPage} />
        </>
      )}
      {downloadError && <Notice error>{downloadError}</Notice>}
      <dialog ref={dialogRef} aria-labelledby="evidence-title" onClose={() => setSelected(null)} className="m-auto w-[calc(100%-2rem)] max-w-xl rounded-2xl border border-white/10 bg-[#0d1422] p-0 text-slate-100 shadow-2xl backdrop:bg-black/70">
        {selected && (
          <section className="glass-panel w-full max-w-xl rounded-2xl p-6">
            <h2 id="evidence-title" className="font-display text-lg font-semibold">Evidence details</h2>
            <dl className="mt-4 space-y-3 text-xs">
              {Object.entries(selected).map(([key, value]) => (
                <div key={key}><dt className="text-slate-500">{key.replaceAll("_", " ")}</dt><dd className="mt-1 break-all font-mono text-slate-200">{value}</dd></div>
              ))}
            </dl>
            <button type="button" autoFocus onClick={() => setSelected(null)} className="mt-5 rounded-lg bg-blue-500 px-4 py-2 text-sm">Close</button>
          </section>
        )}
      </dialog>
    </WorkspacePage>
  );
}

type AnalyticsData = {
  summary: Record<string, number | Record<string, number>>;
  upload_activity: { day: string; count: number }[];
  analysis_status_distribution: Record<string, number>;
  verification_result_distribution: Record<string, number>;
  algorithm_usage: Record<string, number>;
  risk_indicator_distribution: Record<string, number>;
  recent_events: { id: string; event_type: string; created_at: string; details: Record<string, unknown> }[];
  events_total: number;
};

function DistributionChart({
  title,
  distribution,
  color,
}: {
  title: string;
  distribution: Record<string, number>;
  color: string;
}) {
  const rows = Object.entries(distribution)
    .map(([label, count]) => ({ label, count }))
    .filter((item) => item.count > 0);

  return (
    <article className="glass-panel rounded-2xl p-5">
      <h2 className="font-display font-semibold">{title}</h2>
      {!rows.length ? <p className="mt-6 text-sm text-slate-500">No records for this filter.</p> : (
        <div className="mt-5 h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={rows} margin={{ bottom: 20 }}>
              <CartesianGrid stroke="#ffffff12" vertical={false} />
              <XAxis dataKey="label" stroke="#64748b" fontSize={10} interval={0} angle={-15} textAnchor="end" />
              <YAxis stroke="#64748b" fontSize={10} allowDecimals={false} />
              <Tooltip contentStyle={{ background: "#0d1422", border: "1px solid #ffffff20", borderRadius: 10 }} />
              <Bar dataKey="count" fill={color} radius={[5, 5, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
      <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-400">
        {rows.map(({ label, count }) => <li key={label}>{label}: {count}</li>)}
      </ul>
    </article>
  );
}

export function AnalyticsPage() {
  const [search, setSearch] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [page, setPage] = useState(1);
  const { error: downloadError, download } = useDownload();
  const params = queryString({ search, date_from: from, date_to: to, page, page_size: 10 });
  const dateExportParams = queryString({ date_from: from || undefined, date_to: to || undefined });
  const dateExportQuery = dateExportParams ? `?${dateExportParams}` : "";
  const eventExportParams = queryString({ search: search || undefined, date_from: from || undefined, date_to: to || undefined });
  const eventExportQuery = eventExportParams ? `?${eventExportParams}` : "";
  const { data, loading, error, refresh } = useResource<AnalyticsData>(`/analytics?${params}`);
  const cards = useMemo(() => {
    if (!data) return [];
    return Object.entries(data.summary).filter(([, value]) => typeof value === "number") as [string, number][];
  }, [data]);

  return (
    <WorkspacePage title="Analytics and reporting" description="Metrics and event history are queried from your stored files, analyses, cryptographic operations, evidence, and audit records.">
      <div className="flex flex-wrap gap-3">
        <button type="button" onClick={() => void download(`/analytics/export.csv${dateExportQuery}`, "quantumvault-files.csv")} className="inline-flex items-center gap-2 rounded-lg border border-white/10 px-4 py-2.5 text-sm text-cyan-100"><ArrowDownToLine size={15} /> Export CSV</button>
        <button type="button" onClick={() => void download(`/analytics/export.pdf${eventExportQuery}`, "quantumvault-analytics.pdf")} className="inline-flex items-center gap-2 rounded-lg bg-blue-500 px-4 py-2.5 text-sm font-semibold"><ArrowDownToLine size={15} /> Export PDF</button>
      </div>
      {downloadError && <Notice error>{downloadError}</Notice>}
      <QueryFilters searchLabel="Search events" onApply={(filters) => { setSearch(filters.search); setFrom(filters.from); setTo(filters.to); setPage(1); }} />
      {loading && <LoadingNotice />}
      {error && <Notice error>{error} <button type="button" onClick={refresh} className="ml-2 underline">Retry</button></Notice>}
      {data && (
        <>
          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {cards.map(([name, value]) => (
              <article key={name} className="glass-panel rounded-xl p-5">
                <p className="text-xs text-slate-400">{name.replaceAll("_", " ")}</p>
                <p className="mt-3 font-display text-3xl font-semibold">{value}</p>
              </article>
            ))}
          </section>
          <section className="grid gap-5 xl:grid-cols-2">
            <article className="glass-panel rounded-2xl p-5">
              <h2 className="font-display font-semibold">Uploads over time</h2>
              {!data.upload_activity.length ? <p className="mt-6 text-sm text-slate-500">No upload data for this workspace.</p> : (
                <div className="mt-5 h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.upload_activity}>
                      <CartesianGrid stroke="#ffffff12" vertical={false} />
                      <XAxis dataKey="day" stroke="#64748b" fontSize={10} />
                      <YAxis stroke="#64748b" fontSize={10} allowDecimals={false} />
                      <Tooltip contentStyle={{ background: "#0d1422", border: "1px solid #ffffff20", borderRadius: 10 }} />
                      <Bar dataKey="count" fill="#5277ff" radius={[5, 5, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </article>
            <article className="glass-panel rounded-2xl p-5">
              <h2 className="font-display font-semibold">Analysis status distribution</h2>
              <div className="mt-5 space-y-4">
                {Object.entries(data.analysis_status_distribution).length ? Object.entries(data.analysis_status_distribution).map(([label, count]) => (
                  <div key={label} className="flex items-center justify-between rounded-lg bg-white/[0.03] px-4 py-3 text-sm">
                    <span className="text-slate-300">{label}</span><span className="font-mono text-cyan-100">{count}</span>
                  </div>
                )) : <p className="text-sm text-slate-500">No analysis statuses have been recorded.</p>}
              </div>
            </article>
          </section>
          <section className="grid gap-5 xl:grid-cols-3">
            <DistributionChart title="Verification outcomes" distribution={data.verification_result_distribution} color="#34d399" />
            <DistributionChart title="Cryptographic algorithm usage" distribution={data.algorithm_usage} color="#22d3ee" />
            <DistributionChart title="Explainable risk indicators" distribution={data.risk_indicator_distribution} color="#fbbf24" />
          </section>
          <section className="glass-panel space-y-3 rounded-2xl p-5">
            <h2 className="font-display font-semibold">Recent security events</h2>
            {!data.recent_events.length ? <p className="text-sm text-slate-500">No activity recorded for this filter.</p> : data.recent_events.map((event) => (
              <article key={event.id} className="flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.06] py-3 text-sm">
                <span className="text-slate-300">{event.event_type.replaceAll("_", " ")}</span>
                <span className="text-xs text-slate-500">{new Date(event.created_at).toLocaleString()}</span>
              </article>
            ))}
            <PageControls page={page} pageSize={10} total={data.events_total} change={setPage} />
          </section>
        </>
      )}
    </WorkspacePage>
  );
}

export function SettingsPage() {
  const { data, loading, error, refresh } = useResource<{ id: string; email: string; name: string; created_at: string }>("/auth/me");
  return (
    <WorkspacePage title="Application settings" description="Account and security context for the signed-in user.">
      {loading && <LoadingNotice />}
      {error && <Notice error>{error} <button type="button" onClick={refresh} className="ml-2 underline">Retry</button></Notice>}
      {data && (
        <section className="glass-panel max-w-2xl space-y-4 rounded-2xl p-6">
          <h2 className="font-display font-semibold">Account</h2>
          <p className="text-sm text-slate-300">{data.name} · {data.email}</p>
          <p className="text-xs text-slate-500">Account created {new Date(data.created_at).toLocaleString()}</p>
          <div className="flex items-start gap-3 rounded-xl border border-amber-300/15 bg-amber-300/[0.04] p-4 text-xs leading-5 text-amber-100/80">
            <AlertCircle size={16} className="mt-0.5 shrink-0" />
            Password changes, MFA, and account recovery are not implemented. Protect your local master key separately.
          </div>
        </section>
      )}
    </WorkspacePage>
  );
}
