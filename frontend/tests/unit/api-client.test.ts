import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, apiRequest, buildUrl } from "@/lib/api/client";

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
  document.cookie = "synora_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT";
});

describe("buildUrl", () => {
  it("omits empty query values", () => {
    expect(buildUrl("/projects", { search: "", limit: 10, archived: undefined })).toBe(
      "/api/v1/projects?limit=10",
    );
  });
});

describe("apiRequest", () => {
  it("sends the CSRF header on unsafe methods", async () => {
    document.cookie = "synora_csrf=token-123";
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse(200, { ok: true }));
    await apiRequest("/projects", { method: "POST", json: { name: "x" } });
    const init = fetchMock.mock.calls[0]?.[1];
    expect((init?.headers as Record<string, string>)["X-Synora-CSRF"]).toBe("token-123");
    expect(init?.credentials).toBe("include");
  });

  it("parses the standard error envelope", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      jsonResponse(422, {
        error: { code: "validation_failed", message: "Bad input", details: { issues: [] } },
      }),
    );
    const error = await apiRequest("/projects").catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(422);
    expect((error as ApiError).code).toBe("validation_failed");
  });

  it("refreshes the session once after a 401 and retries", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        jsonResponse(401, { error: { code: "unauthenticated", message: "x" } }),
      )
      .mockResolvedValueOnce(jsonResponse(200, {}))
      .mockResolvedValueOnce(jsonResponse(200, { items: [] }));
    const result = await apiRequest<{ items: unknown[] }>("/projects");
    expect(result.items).toEqual([]);
    expect(fetchMock.mock.calls[1]?.[0]).toBe("/api/v1/auth/refresh");
  });

  it("does not attempt a refresh for auth routes", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse(401, { error: { code: "unauthenticated", message: "no" } }));
    await expect(apiRequest("/auth/me")).rejects.toBeInstanceOf(ApiError);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
