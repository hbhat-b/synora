import { beforeEach, describe, expect, it } from "vitest";

import { THEME_STORAGE_KEY, useThemeStore } from "@/stores/theme-store";

describe("theme store", () => {
  beforeEach(() => {
    document.documentElement.dataset.theme = "dark";
    localStorage.clear();
    useThemeStore.setState({ theme: "dark" });
  });

  it("toggles between dark and light and persists the choice", () => {
    useThemeStore.getState().toggle();
    expect(useThemeStore.getState().theme).toBe("light");
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
    useThemeStore.getState().toggle();
    expect(document.documentElement.dataset.theme).toBe("dark");
  });

  it("hydrates from the document attribute set before React loads", () => {
    document.documentElement.dataset.theme = "light";
    useThemeStore.getState().hydrate();
    expect(useThemeStore.getState().theme).toBe("light");
  });
});
