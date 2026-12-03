/* 阅读沉淀：进度、续读位置、目录抽屉、划线。数据只留在本机。 */
(function () {
  var STORE = "bamang-dadao:v1";
  function load() {
    try { return JSON.parse(localStorage.getItem(STORE) || "{}"); }
    catch (e) { return {}; }
  }
  function save(data) {
    try { localStorage.setItem(STORE, JSON.stringify(data)); } catch (e) {}
  }
  function state() {
    var d = load();
    d.essays = d.essays || {};
    d.highlights = d.highlights || {};
    return d;
  }

  function essayId() {
    var el = document.querySelector("[data-essay-id]");
    return el ? el.getAttribute("data-essay-id") : "";
  }

  function initProgressAndResume() {
    var id = essayId();
    if (!id) return;
    var bar = document.getElementById("progress-bar");
    var article = document.querySelector(".article");
    if (!article) return;

    var ticking = false;
    function measure() {
      var start = article.getBoundingClientRect().top + window.scrollY;
      var height = article.offsetHeight;
      var max = Math.max(1, height - window.innerHeight + 80);
      var p = (window.scrollY - start + 40) / max;
      p = Math.min(1, Math.max(0, p));
      if (bar) bar.style.width = (p * 100).toFixed(2) + "%";
      var d = state();
      d.essays[id] = {
        scroll: Math.round(window.scrollY),
        progress: p,
        title: document.title.replace(/\s*[·|].*$/, ""),
        href: location.pathname + location.search,
        updated: Date.now()
      };
      d.last = id;
      save(d);
      highlightToc();
      ticking = false;
    }
    function onScroll() {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(measure);
    }

    var d = state();
    var rec = d.essays[id];
    if (rec && typeof rec.scroll === "number" && rec.scroll > 80 && !location.hash) {
      window.scrollTo(0, rec.scroll);
    }
    measure();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
  }

  function highlightToc() {
    var links = document.querySelectorAll(".toc a[href^='#']");
    if (!links.length) return;
    var heads = [];
    links.forEach(function (a) {
      var id = decodeURIComponent(a.getAttribute("href").slice(1));
      var el = document.getElementById(id);
      if (el) heads.push({ el: el, a: a });
    });
    var current = heads[0] && heads[0].a;
    var y = window.scrollY + 120;
    heads.forEach(function (h) {
      if (h.el.offsetTop <= y) current = h.a;
    });
    links.forEach(function (a) { a.classList.toggle("is-current", a === current); });
  }

  function initTocDrawer() {
    var btn = document.querySelector(".toc-btn");
    var toc = document.querySelector(".toc");
    if (!btn || !toc) return;
    var backdrop = document.createElement("button");
    backdrop.className = "toc-backdrop";
    backdrop.type = "button";
    backdrop.setAttribute("aria-label", "关闭目录");
    document.body.appendChild(backdrop);

    function open() {
      document.body.classList.add("toc-open");
      btn.setAttribute("aria-expanded", "true");
      toc.setAttribute("tabindex", "-1");
      toc.focus();
    }
    function close() {
      document.body.classList.remove("toc-open");
      btn.setAttribute("aria-expanded", "false");
    }
    btn.addEventListener("click", function () {
      if (document.body.classList.contains("toc-open")) close();
      else open();
    });
    backdrop.addEventListener("click", close);
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") close();
    });
    toc.addEventListener("click", function (e) {
      var a = e.target.closest("a");
      if (a && window.matchMedia("(max-width: 900px)").matches) close();
    });
  }

  function initHomeResume() {
    var slot = document.getElementById("resume-slot");
    if (!slot) return;
    var d = state();
    var id = d.last;
    var rec = id && d.essays[id];
    if (!rec || !rec.href) return;
    var pct = rec.progress ? Math.round(rec.progress * 100) : 0;
    if (pct < 3) return;
    slot.hidden = false;
    var a = slot.querySelector("a");
    var meta = slot.querySelector(".resume-meta");
    if (a) {
      a.href = rec.href;
      a.textContent = rec.title || "继续阅读";
    }
    if (meta) meta.textContent = pct >= 96 ? "上次已近文末" : "上次读到约 " + pct + "%";
  }

  /* 划线：用选区文本 + 前后文定位，刷新后尽量恢复。 */
  function initHighlights() {
    var root = document.querySelector(".prose");
    var id = essayId();
    if (!root || !id) return;

    var bar = document.createElement("div");
    bar.className = "hl-bar";
    bar.hidden = true;
    bar.innerHTML = '<button type="button" data-act="mark">划线</button><button type="button" data-act="clear">取消</button>';
    document.body.appendChild(bar);

    function applyAll() {
      clearMarks(root);
      var d = state();
      var list = d.highlights[id] || [];
      list.forEach(function (item) { paint(root, item); });
    }

    function clearMarks(scope) {
      scope.querySelectorAll("mark.hl").forEach(function (m) {
        var p = m.parentNode;
        while (m.firstChild) p.insertBefore(m.firstChild, m);
        p.removeChild(m);
        p.normalize();
      });
    }

    function paint(scope, item) {
      var hay = scope.textContent;
      var needle = item.text;
      if (!needle) return;
      var start = 0;
      if (item.prefix) {
        var p = hay.indexOf(item.prefix + needle);
        if (p !== -1) start = p + item.prefix.length;
        else start = hay.indexOf(needle);
      } else start = hay.indexOf(needle);
      if (start < 0) return;
      var end = start + needle.length;
      var walker = document.createTreeWalker(scope, NodeFilter.SHOW_TEXT, null);
      var pos = 0, node, range = null;
      while ((node = walker.nextNode())) {
        var next = pos + node.nodeValue.length;
        if (!range && end > pos && start < next) {
          range = document.createRange();
          range.setStart(node, Math.max(0, start - pos));
        }
        if (range && end <= next) {
          range.setEnd(node, Math.max(0, end - pos));
          break;
        }
        pos = next;
      }
      if (!range) return;
      try {
        var mark = document.createElement("mark");
        mark.className = "hl";
        range.surroundContents(mark);
      } catch (e) {
        /* 跨元素选区时放弃这一条，避免把结构拆坏 */
      }
    }

    function snippet(text, i, len, before) {
      if (before) return text.slice(Math.max(0, i - 24), i);
      return text.slice(i + len, i + len + 24);
    }

    function currentSelection() {
      var sel = window.getSelection();
      if (!sel || sel.isCollapsed || !sel.rangeCount) return null;
      var range = sel.getRangeAt(0);
      if (!root.contains(range.commonAncestorContainer)) return null;
      var text = String(sel).replace(/\s+/g, " ").trim();
      if (text.length < 2) return null;
      return { sel: sel, range: range, text: String(sel) };
    }

    function placeBar(range) {
      var rect = range.getBoundingClientRect();
      bar.hidden = false;
      var top = window.scrollY + rect.top - bar.offsetHeight - 8;
      var left = window.scrollX + rect.left + rect.width / 2 - bar.offsetWidth / 2;
      bar.style.top = Math.max(window.scrollY + 8, top) + "px";
      bar.style.left = Math.max(8, left) + "px";
    }

    function hideBar() { bar.hidden = true; }

    document.addEventListener("mouseup", function () {
      var cur = currentSelection();
      if (!cur) { hideBar(); return; }
      placeBar(cur.range);
    });
    document.addEventListener("touchend", function () {
      setTimeout(function () {
        var cur = currentSelection();
        if (!cur) { hideBar(); return; }
        placeBar(cur.range);
      }, 0);
    }, { passive: true });
    document.addEventListener("scroll", hideBar, { passive: true });

    bar.addEventListener("mousedown", function (e) { e.preventDefault(); });
    bar.addEventListener("click", function (e) {
      var act = e.target.getAttribute("data-act");
      var cur = currentSelection();
      if (!cur) { hideBar(); return; }
      var raw = cur.text;
      var d = state();
      var list = d.highlights[id] || [];
      if (act === "mark") {
        var hay = root.textContent;
        var idx = hay.indexOf(raw);
        list = list.filter(function (x) { return x.text !== raw; });
        list.push({
          text: raw,
          prefix: idx >= 0 ? snippet(hay, idx, raw.length, true) : "",
          suffix: idx >= 0 ? snippet(hay, idx, raw.length, false) : ""
        });
      } else if (act === "clear") {
        list = list.filter(function (x) {
          return raw.indexOf(x.text) === -1 && x.text.indexOf(raw) === -1;
        });
      }
      d.highlights[id] = list;
      save(d);
      hideBar();
      window.getSelection().removeAllRanges();
      applyAll();
    });

    applyAll();
  }

  initProgressAndResume();
  initTocDrawer();
  initHomeResume();
  initHighlights();
})();
