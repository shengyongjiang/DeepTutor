import {
  DEFAULT_UI_LAYOUT,
  UI_LAYOUT_ATTRIBUTE,
  UI_LAYOUT_STORAGE_KEY,
} from "@/lib/ui-layout";
import { THEME_PACK_STYLE_ID } from "@/lib/theme";

/**
 * ThemeScript - Initializes theme from localStorage before React hydration
 * This prevents the flash of wrong theme on page load.
 *
 * Must be a Server Component: in Next.js / React 19, <script> tags rendered
 * by Client Components are inert on the client. Rendering it from the server
 * inlines the snippet into the SSR HTML so the browser executes it before
 * hydration.
 *
 * External theme packs are handled here too: their CSS is cached in
 * localStorage, so the first frame can carry both the fallback classes and the
 * `<style>` element without waiting for the network or hydration.
 */
export default function ThemeScript() {
  const themeScript = `
    (function() {
      var root = document.documentElement;
      var BUILT_IN = ['light', 'dark', 'glass', 'snow'];
      var META_PREFIX = 'deeptutor.theme-pack-meta:';
      var CSS_PREFIX = 'deeptutor.theme-pack:';
      var STYLE_ID = '${THEME_PACK_STYLE_ID}';
      function clearPackCss() {
        var existing = document.getElementById(STYLE_ID);
        if (existing) existing.parentNode.removeChild(existing);
      }
      function readJson(key) {
        try {
          var raw = localStorage.getItem(key);
          return raw ? JSON.parse(raw) : null;
        } catch (e) {
          return null;
        }
      }
      try {
        var stored = localStorage.getItem('deeptutor-theme');
        var meta = null;
        if (stored && BUILT_IN.indexOf(stored) === -1 && /^[a-z0-9][a-z0-9-]{0,62}$/.test(stored)) {
          meta = readJson(META_PREFIX + stored);
          if (
            !meta ||
            BUILT_IN.indexOf(meta.based_on) === -1 ||
            (meta.mode !== 'light' && meta.mode !== 'dark' && meta.mode !== 'both')
          ) {
            meta = null;
          }
        }

        root.classList.remove('dark', 'theme-glass', 'theme-snow');
        clearPackCss();

        if (meta) {
          // External pack: fall back to the built-in palette it was derived
          // from until the server-rendered CSS is cached/injected below.
          var dark =
            meta.mode === 'dark'
              ? true
              : meta.mode === 'light'
                ? false
                : window.matchMedia('(prefers-color-scheme: dark)').matches;
          root.setAttribute('data-theme', stored);
          if (dark) root.classList.add('dark');
          if (meta.based_on === 'glass') root.classList.add('theme-glass');
          if (meta.based_on === 'snow') root.classList.add('theme-snow');
          var cached = readJson(CSS_PREFIX + stored);
          if (cached && typeof cached.css === 'string') {
            var style = document.createElement('style');
            style.id = STYLE_ID;
            style.textContent = cached.css;
            document.head.appendChild(style);
          }
        } else if (stored === 'dark') {
          root.setAttribute('data-theme', 'dark');
          root.classList.add('dark');
        } else if (stored === 'glass') {
          root.setAttribute('data-theme', 'glass');
          root.classList.add('dark', 'theme-glass');
        } else if (stored === 'snow') {
          root.setAttribute('data-theme', 'snow');
          root.classList.add('theme-snow');
        } else if (stored === 'light') {
          root.setAttribute('data-theme', 'light');
        } else {
          // Missing, "system", or unrecognized: paint the OS palette for this
          // load only. Do not freeze it into localStorage.
          if (window.matchMedia('(prefers-color-scheme: dark)').matches) {
            root.setAttribute('data-theme', 'dark');
            root.classList.add('dark');
          } else {
            root.setAttribute('data-theme', 'snow');
            root.classList.add('theme-snow');
          }
        }
      } catch (e) {
        /* localStorage may be disabled */
      }
      // UI layout tokens (see lib/ui-layout.ts) must also paint before React.
      try {
        const layout = localStorage.getItem('${UI_LAYOUT_STORAGE_KEY}');
        document.documentElement.setAttribute(
          '${UI_LAYOUT_ATTRIBUTE}',
          layout === 'classic' || layout === 'modern' ? layout : '${DEFAULT_UI_LAYOUT}',
        );
      } catch (e) {
        document.documentElement.setAttribute('${UI_LAYOUT_ATTRIBUTE}', '${DEFAULT_UI_LAYOUT}');
      }
      // Paint the Windows desktop frame before hydration and keep its marker
      // on the document root across navigations.
      if (/\\bOpenDeepTutor\\/\\S+\\s+\\(Windows(?:;|\\))/i.test(navigator.userAgent)) {
        document.documentElement.dataset.desktopFrame = 'windows';
      }
    })();
  `;

  return (
    <script
      dangerouslySetInnerHTML={{ __html: themeScript }}
      suppressHydrationWarning
    />
  );
}
