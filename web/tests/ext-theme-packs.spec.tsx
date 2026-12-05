import { render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import ThemeScript from "@/components/ThemeScript";
import {
  applyThemeToDocument,
  isBuiltInTheme,
  isValidThemeId,
  readCachedThemePackMeta,
  THEME_PACK_META_CACHE_PREFIX,
  THEME_PACK_STYLE_ID,
  THEME_STORAGE_KEY,
  themeUsesDarkCanvas,
} from "@/lib/theme";
import {
  activateThemePack,
  getThemePacksSnapshot,
  loadThemePacks,
  subscribeThemePacks,
} from "@/lib/theme-packs";

const PACK = {
  id: "academic-paper",
  name: { en: "Academic Paper", zh: "学术纸感" },
  version: "1.0.0",
  author: "DeepTutor",
  mode: "light",
  based_on: "light",
  preview: {
    background: "#f7f1e3",
    primary: "#1f4d78",
    foreground: "#241d16",
    card: "#fffdf7",
  },
  css_url: "/api/ext/themes/academic-paper/tokens.css",
  etag: "abc123",
};

const PACK_CSS = `html[data-theme="academic-paper"] {\n  --background: #f7f1e3;\n}\n`;

function jsonResponse(body: unknown, init: ResponseInit = {}) {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
    ...init,
  });
}

function installColorScheme(dark: boolean) {
  Object.defineProperty(window, "matchMedia", {
    configurable: true,
    value: (query: string) => ({
      matches: dark && query.includes("prefers-color-scheme: dark"),
      media: query,
      onchange: null,
      addListener() {},
      removeListener() {},
      addEventListener() {},
      removeEventListener() {},
      dispatchEvent() {
        return false;
      },
    }),
  });
}

function runThemeScript() {
  const view = render(<ThemeScript />);
  const code = view.container.querySelector("script")?.textContent ?? "";
  expect(code).not.toBe("");
  new Function(code)();
  view.unmount();
}

afterEach(() => {
  localStorage.clear();
  document.documentElement.className = "";
  delete document.documentElement.dataset.theme;
  document.getElementById(THEME_PACK_STYLE_ID)?.remove();
  vi.restoreAllMocks();
});

describe("theme id validation", () => {
  it("accepts external pack ids and rejects built-ins or unsafe shapes", () => {
    expect(isValidThemeId("academic-paper")).toBe(true);
    expect(isValidThemeId("light")).toBe(false);
    expect(isValidThemeId("system")).toBe(false);
    expect(isValidThemeId("../escape")).toBe(false);
    expect(isBuiltInTheme("glass")).toBe(true);
    expect(isBuiltInTheme("academic-paper")).toBe(false);
  });
});

describe("applyThemeToDocument", () => {
  it("paints a light pack without the dark fallback classes", () => {
    applyThemeToDocument("academic-paper", { based_on: "light", mode: "light" });

    expect(document.documentElement.dataset.theme).toBe("academic-paper");
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(document.documentElement.classList.contains("theme-snow")).toBe(false);
  });

  it("keeps the fallback classes of the palette a pack was based on", () => {
    applyThemeToDocument("forest-night", { based_on: "dark", mode: "dark" });
    expect(document.documentElement.classList.contains("dark")).toBe(true);

    applyThemeToDocument("forest-night", { based_on: "glass", mode: "dark" });
    expect(document.documentElement.classList.contains("theme-glass")).toBe(true);

    applyThemeToDocument("snow-pack", { based_on: "snow", mode: "light" });
    expect(document.documentElement.classList.contains("theme-snow")).toBe(true);
    expect(themeUsesDarkCanvas("snow-pack")).toBe(false);
  });

  it("removes the injected pack stylesheet when a built-in palette wins", () => {
    const style = document.createElement("style");
    style.id = THEME_PACK_STYLE_ID;
    document.head.appendChild(style);

    applyThemeToDocument("light");

    expect(document.getElementById(THEME_PACK_STYLE_ID)).toBeNull();
    expect(document.documentElement.dataset.theme).toBe("light");
  });
});

describe("first paint before hydration", () => {
  it("injects a cached external pack and its fallback classes synchronously", () => {
    installColorScheme(false);
    localStorage.setItem(THEME_STORAGE_KEY, "academic-paper");
    localStorage.setItem(
      `${THEME_PACK_META_CACHE_PREFIX}academic-paper`,
      JSON.stringify({ based_on: "light", mode: "light", version: "1.0.0", etag: "abc123" }),
    );
    localStorage.setItem(
      "deeptutor.theme-pack:academic-paper",
      JSON.stringify({ css: PACK_CSS, version: "1.0.0", etag: "abc123" }),
    );

    runThemeScript();

    expect(document.documentElement.dataset.theme).toBe("academic-paper");
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(document.getElementById(THEME_PACK_STYLE_ID)?.textContent).toContain(
      'html[data-theme="academic-paper"]',
    );
  });

  it("falls back to the OS palette when the pack cache is missing", () => {
    installColorScheme(true);
    localStorage.setItem(THEME_STORAGE_KEY, "removed-pack");

    runThemeScript();

    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(document.getElementById(THEME_PACK_STYLE_ID)).toBeNull();
  });
});

describe("theme pack store", () => {
  it("lists valid packs and drops malformed rows", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        jsonResponse([
          PACK,
          { ...PACK, id: "light" },
          { ...PACK, id: "Bad Id" },
          { ...PACK, id: "auto-theme", css_url: "https://evil.test/x.css" },
        ]),
      ),
    );
    const seen: number[] = [];
    const unsubscribe = subscribeThemePacks(() => seen.push(getThemePacksSnapshot().length));

    await loadThemePacks({ force: true });

    expect(getThemePacksSnapshot().map((pack) => pack.id)).toEqual(["academic-paper", "auto-theme"]);
    expect(getThemePacksSnapshot()[1].css_url).toBe("/api/ext/themes/auto-theme/tokens.css");
    expect(seen).toContain(2);
    unsubscribe();
  });

  it("fetches, injects and caches the rendered CSS", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/ext/themes")) return jsonResponse([PACK]);
      return new Response(PACK_CSS, {
        status: 200,
        headers: { "Content-Type": "text/css", ETag: '"abc123"' },
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    const meta = await activateThemePack("academic-paper");

    expect(meta?.id).toBe("academic-paper");
    expect(document.getElementById(THEME_PACK_STYLE_ID)?.textContent).toBe(PACK_CSS);
    expect(readCachedThemePackMeta("academic-paper")?.based_on).toBe("light");
    const cached = JSON.parse(localStorage.getItem("deeptutor.theme-pack:academic-paper") ?? "{}");
    expect(cached.css).toBe(PACK_CSS);
    expect(cached.etag).toBe("abc123");
  });

  it("revalidates with the cached ETag instead of downloading the CSS again", async () => {
    localStorage.setItem(
      "deeptutor.theme-pack:academic-paper",
      JSON.stringify({ css: PACK_CSS, version: "1.0.0", etag: "abc123" }),
    );
    localStorage.setItem(
      `${THEME_PACK_META_CACHE_PREFIX}academic-paper`,
      JSON.stringify({ based_on: "light", mode: "light", version: "1.0.0", etag: "abc123" }),
    );
    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      if (String(input).endsWith("/api/ext/themes")) return jsonResponse([PACK]);
      return new Response(null, { status: 304 });
    });
    vi.stubGlobal("fetch", fetchMock);

    await activateThemePack("academic-paper");

    const cssCall = fetchMock.mock.calls.find(([url]) => String(url).includes("tokens.css"));
    expect(cssCall?.[1]?.headers).toEqual({ "If-None-Match": '"abc123"' });
    expect(document.getElementById(THEME_PACK_STYLE_ID)?.textContent).toBe(PACK_CSS);
  });
});

describe("stale pack caches", () => {
  it("refetches the CSS when the cached ETag no longer matches the server", async () => {
    localStorage.setItem(
      "deeptutor.theme-pack:academic-paper",
      JSON.stringify({ css: "html[data-theme=\"academic-paper\"] { --primary: #000; }", etag: "old" }),
    );
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).endsWith("/api/ext/themes")) return jsonResponse([PACK]);
      return new Response(PACK_CSS, { status: 200, headers: { ETag: '"abc123"' } });
    });
    vi.stubGlobal("fetch", fetchMock);

    await activateThemePack("academic-paper");

    const cssCall = fetchMock.mock.calls.find(([url]) => String(url).includes("tokens.css"));
    expect(cssCall?.[1]?.headers).toBeUndefined();
    expect(document.getElementById(THEME_PACK_STYLE_ID)?.textContent).toBe(PACK_CSS);
  });

  it("drops the stylesheet when the server no longer has the pack", async () => {
    localStorage.setItem(
      "deeptutor.theme-pack:academic-paper",
      JSON.stringify({ css: PACK_CSS, etag: "abc123" }),
    );
    localStorage.setItem(
      `${THEME_PACK_META_CACHE_PREFIX}academic-paper`,
      JSON.stringify({ based_on: "light", mode: "light", etag: "abc123" }),
    );
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        if (String(input).endsWith("/api/ext/themes")) return jsonResponse([]);
        return new Response(null, { status: 404 });
      }),
    );

    await activateThemePack("academic-paper");

    expect(document.getElementById(THEME_PACK_STYLE_ID)).toBeNull();
  });
});
