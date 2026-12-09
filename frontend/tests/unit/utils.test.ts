import { describe, expect, it } from "vitest";

import { formatBytes, formatDuration, formatRelative, formatTimecode } from "@/lib/utils";

describe("formatBytes", () => {
  it("formats across units", () => {
    expect(formatBytes(0)).toBe("0 B");
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(1536)).toBe("1.5 KB");
    expect(formatBytes(50 * 1024 ** 3)).toBe("50 GB");
  });
});

describe("formatDuration", () => {
  it("handles missing and long values", () => {
    expect(formatDuration(null)).toBe("—");
    expect(formatDuration(65)).toBe("1:05");
    expect(formatDuration(3725)).toBe("1:02:05");
  });
});

describe("formatTimecode", () => {
  it("includes milliseconds", () => {
    expect(formatTimecode(12.48)).toBe("0:12.480");
    expect(formatTimecode(12.48, false)).toBe("0:12");
  });
});

describe("formatRelative", () => {
  it("describes past times", () => {
    const now = new Date("2026-12-09T12:00:00Z");
    expect(formatRelative("2026-12-09T11:59:30Z", now)).toBe("just now");
    expect(formatRelative("2026-12-09T10:00:00Z", now)).toBe("2 hours ago");
    expect(formatRelative("2026-12-08T12:00:00Z", now)).toBe("yesterday");
  });
});
