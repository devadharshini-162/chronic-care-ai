import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiClientError, fetchHealth, fetchVersion } from "../api/client";

describe("API client", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("returns health payload on 200", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ status: "ok", environment: "development" }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );

    const data = await fetchHealth();
    expect(data).toEqual({ status: "ok", environment: "development" });
  });

  it("throws ApiClientError with structured error payload on non-2xx", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({ error: { code: "NOT_FOUND", message: "Missing resource" } }),
          { status: 404, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );

    await expect(fetchVersion()).rejects.toMatchObject({
      name: "ApiClientError",
      status: 404,
      code: "NOT_FOUND",
      message: "Missing resource",
    });
  });

  it("throws ApiClientError with NETWORK_ERROR when fetch rejects", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    await expect(fetchHealth()).rejects.toBeInstanceOf(ApiClientError);
    await expect(fetchHealth()).rejects.toMatchObject({
      status: 0,
      code: "NETWORK_ERROR",
    });
  });
});
