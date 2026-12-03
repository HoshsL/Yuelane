import { userHeaders } from "./currentUser";

export const SESSION_EXPIRED = "yuelane:session-expired";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function parseError(response: Response): Promise<ApiError> {
  try {
    const body = (await response.json()) as {
      detail?: string | Array<{ msg?: string }> | { message?: string; code?: string };
    };
    if (typeof body.detail === "string") {
      return new ApiError(body.detail, response.status);
    }
    if (Array.isArray(body.detail)) {
      return new ApiError(body.detail.map((item) => item.msg).filter(Boolean).join("；"), response.status);
    }
    if (body.detail?.message) {
      return new ApiError(body.detail.message, response.status, body.detail.code);
    }
  } catch {
    // Fall through to the status-based message.
  }
  return new ApiError(`请求失败（${response.status}）`, response.status);
}

export async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...userHeaders(),
        ...init?.headers,
      },
    });
  } catch (error) {
    if (init?.signal?.aborted) throw error;
    throw new ApiError("无法连接本地服务，请确认后端已启动。", 0);
  }
  if (!response.ok) {
    const error = await parseError(response);
    if (error.code === "authentication_required") window.dispatchEvent(new Event(SESSION_EXPIRED));
    throw error;
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export function apiGet<T>(path: string): Promise<T> {
  return requestJson<T>(path);
}

export function apiPost<T>(path: string, body: unknown): Promise<T> {
  return requestJson<T>(path, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function apiDelete<T>(path: string): Promise<T> {
  return requestJson<T>(path, { method: "DELETE" });
}

export function apiPatch<T>(path: string, body: unknown): Promise<T> {
  return requestJson<T>(path, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}
