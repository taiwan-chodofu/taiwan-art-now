/* Instant tap feedback for links to /discover. The server can take a while to
 * answer after idling (free-tier cold start), and without feedback the link
 * looks dead. Shows a small status toast and dims the tapped link; both are
 * cleared on pageshow so a back/forward-cache restore never keeps them.
 */
(function () {
  "use strict";
  var TEXT = {
    zh: "正在開啟「發現」…（可能需要幾秒鐘）",
    ja: "「発見」を開いています…（数秒かかることがあります）",
    en: "Opening Discover… (this can take a few seconds)"
  };
  var toast = null, dimmed = null;
  function lang() {
    var m = /[?&]lang=(zh|ja|en)\b/.exec(location.search);
    return m ? m[1] : "zh";
  }
  function clear() {
    if (toast && toast.parentNode) toast.parentNode.removeChild(toast);
    toast = null;
    if (dimmed) { dimmed.style.opacity = ""; dimmed = null; }
  }
  document.addEventListener("click", function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target && e.target.closest ? e.target.closest('a[href^="/discover"]') : null;
    if (!a || (a.target && a.target !== "_self")) return;
    clear();
    dimmed = a; a.style.opacity = "0.6";
    toast = document.createElement("div");
    toast.setAttribute("role", "status");
    toast.textContent = TEXT[lang()] || TEXT.zh;
    toast.style.cssText = "position:fixed;left:50%;bottom:84px;transform:translateX(-50%);" +
      "max-width:90vw;padding:10px 16px;border-radius:999px;background:rgba(0,0,0,.82);" +
      "color:#fff;font-size:14px;line-height:1.4;z-index:2147483000;pointer-events:none;";
    document.body.appendChild(toast);
  }, true);
  window.addEventListener("pageshow", clear);
})();
