// Runs in <head> before first paint: a static string, so the CSP hash computed from the exported HTML stays stable.
// Mirrors getResolvedTheme (themeStore.ts). The Telegram script may not have run yet, so inside Telegram the launch
// parameters it would read (URL fragment, or sessionStorage on a reload) are parsed here; its dark test is `hsp < 120`.
export const THEME_SCRIPT = `(function () {
  var theme = null;
  try { theme = localStorage.getItem("pl_theme"); } catch (e) {}
  if (theme !== "light" && theme !== "dark") {
    var scheme = null;
    try {
      var app = window.Telegram && window.Telegram.WebApp;
      if (app && app.initData) {
        scheme = app.colorScheme;
      } else {
        var query = new URLSearchParams(location.hash.slice(1));
        var data = query.get("tgWebAppData");
        var params = query.get("tgWebAppThemeParams");
        if (!data) {
          var saved = JSON.parse(sessionStorage.getItem("__telegram__initParams") || "{}");
          data = saved.tgWebAppData;
          params = saved.tgWebAppThemeParams;
        }
        var bg = data && params ? JSON.parse(params).bg_color : null;
        if (bg) {
          var hex = bg.replace(/[\\s#]/g, "");
          if (hex.length === 3) hex = hex[0] + hex[0] + hex[1] + hex[1] + hex[2] + hex[2];
          var r = parseInt(hex.slice(0, 2), 16), g = parseInt(hex.slice(2, 4), 16), b = parseInt(hex.slice(4, 6), 16);
          scheme = 120 > Math.sqrt(0.299 * r * r + 0.587 * g * g + 0.114 * b * b) ? "dark" : "light";
        }
      }
    } catch (e) {}
    if (scheme !== "light" && scheme !== "dark") {
      scheme = window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
    }
    theme = scheme;
  }
  document.documentElement.setAttribute("data-theme", theme);
})();`;
