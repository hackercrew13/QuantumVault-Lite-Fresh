const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8001/api";

export class ApiError extends Error {
  readonly status: number;

  constructor(
    message: string,
    status: number,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

let csrfToken: string | null = null;
let csrfRequest: Promise<string> | null = null;

export function setCsrfToken(token: string | null) {
  csrfToken = token;
}

async function getCsrfToken(): Promise<string> {
  if (csrfToken) return csrfToken;
  if (!csrfRequest) {
    csrfRequest = fetch(`${API_BASE}/auth/csrf`, {
      credentials: "include",
      headers: { Accept: "application/json" },
    })
      .then(async (response) => {
        if (!response.ok) throw new ApiError("Unable to initialize request protection.", response.status);
        const payload = (await response.json()) as { csrf_token: string };
        csrfToken = payload.csrf_token;
        return payload.csrf_token;
      })
      .finally(() => {
        csrfRequest = null;
      });
  }
  return csrfRequest;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const method = (options.method ?? "GET").toUpperCase();
  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");
  if (method !== "GET" && method !== "HEAD" && method !== "OPTIONS") {
    headers.set("X-CSRF-Token", await getCsrfToken());
  }
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    method,
    headers,
    credentials: "include",
  });
  if (!response.ok) {
    let message = `Request failed (${response.status}).`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) message = body.detail;
    } catch {
      message = `Request failed (${response.status}); the server returned an invalid error response.`;
    }
    throw new ApiError(message, response.status);
  }
  if (response.status === 204) return undefined as T;
  const body = (await response.json()) as T & { csrf_token?: string };
  if (body.csrf_token) setCsrfToken(body.csrf_token);
  return body;
}

export async function downloadFile(
  path: string,
  filename: string,
  method: "GET" | "POST" = "GET",
): Promise<void> {
  const headers = new Headers();
  if (method === "POST") headers.set("X-CSRF-Token", await getCsrfToken());
  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    credentials: "include",
  });
  if (!response.ok) {
    let message = `Download failed (${response.status}).`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) message = body.detail;
    } catch {
      message = `Download failed (${response.status}); the server returned an invalid error response.`;
    }
    throw new ApiError(message, response.status);
  }
  const objectUrl = URL.createObjectURL(await response.blob());
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(objectUrl);
}
