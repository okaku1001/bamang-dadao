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
      if (bar) {
        bar.style.width = (p * 100).toFixed(2) + "%";
        var wrap = bar.parentElement;
        if (wrap) wrap.classList.toggle("is-on", p > 0.02 || window.scrollY > 80);
      }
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
      placeResumeMark(rec.scroll);
    }
    measure();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
  }


  function placeResumeMark(savedScroll) {
    if (document.querySelector(".resume-here")) return;
    var prose = document.querySelector(".prose");
    if (!prose) return;
    var y0 = (typeof savedScroll === "number" ? savedScroll : window.scrollY) + 96;
    var children = prose.children;
    var target = null;
    for (var i = 0; i < children.length; i++) {
      var y = children[i].getBoundingClientRect().top + window.scrollY;
      if (y >= y0) {
        target = children[i];
        break;
      }
    }
    if (!target) return;
    var mark = document.createElement("p");
    mark.className = "resume-here";
    mark.setAttribute("role", "status");
    mark.textContent = "上次读到这里";
    target.parentNode.insertBefore(mark, target);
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
    var line = 140;
    heads.forEach(function (h) {
      if (h.el.getBoundingClientRect().top <= line) current = h.a;
    });
    links.forEach(function (a) { a.classList.toggle("is-current", a === current); });
  }

  function narrowEssay() {
    return window.matchMedia("(max-width: 980px)").matches;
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
    function close(opts) {
      if (!document.body.classList.contains("toc-open")) return;
      document.body.classList.remove("toc-open");
      btn.setAttribute("aria-expanded", "false");
      if (!opts || opts.restore !== false) btn.focus();
    }
    btn.addEventListener("click", function () {
      if (document.body.classList.contains("toc-open")) close({ restore: false });
      else open();
    });
    var closeBtn = toc.querySelector(".toc-close");
    if (closeBtn) closeBtn.addEventListener("click", function () { close(); });
    backdrop.addEventListener("click", function () { close(); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") close();
    });
    toc.addEventListener("click", function (e) {
      var a = e.target.closest("a");
      if (a && narrowEssay()) close({ restore: false });
    });
    window.addEventListener("resize", function () {
      if (!narrowEssay()) close({ restore: false });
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
    bar.setAttribute("role", "toolbar");
    bar.setAttribute("aria-label", "划线");
    bar.innerHTML = '<button type="button" data-act="mark">划线</button><button type="button" data-act="clear">去掉划线</button>';
    document.body.appendChild(bar);

    function collapse(s) {
      return String(s || "").replace(/\s+/g, " ").trim();
    }
    function findInHay(hay, needle, prefix) {
      var n = collapse(needle);
      if (!n) return -1;
      if (prefix) {
        var bundled = collapse(prefix + needle);
        var p = collapse(hay).indexOf(bundled);
        if (p !== -1) {
          /* map collapsed index back approximately via raw search of needle */
          var raw = hay.indexOf(needle);
          if (raw !== -1) return raw;
        }
      }
      return hay.indexOf(needle);
    }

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
      var start = findInHay(hay, needle, item.prefix);
      if (start < 0 && collapse(needle) !== needle) {
        /* fall back: first occurrence of collapsed match is skipped if raw differs */
        start = hay.indexOf(collapse(needle));
      }
      if (item.prefix && start >= 0 && hay.substr(start, needle.length) !== needle) {
        start = hay.indexOf(needle);
      }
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
      var head = document.querySelector(".site-head");
      var headBottom = head ? head.getBoundingClientRect().bottom : 8;
      var gap = 8;
      var top = window.scrollY + rect.top - bar.offsetHeight - gap;
      var minTop = window.scrollY + Math.max(gap, headBottom + gap);
      if (top < minTop) top = window.scrollY + rect.bottom + gap;
      var left = window.scrollX + rect.left + rect.width / 2 - bar.offsetWidth / 2;
      var maxLeft = window.scrollX + window.innerWidth - bar.offsetWidth - gap;
      bar.style.top = Math.max(minTop, top) + "px";
      bar.style.left = Math.max(window.scrollX + gap, Math.min(left, maxLeft)) + "px";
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
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !bar.hidden) hideBar();
    });

    bar.addEventListener("mousedown", function (e) { e.preventDefault(); });
    bar.addEventListener("click", function (e) {
      var act = e.target.getAttribute("data-act");
      var cur = currentSelection();
      if (!cur) { hideBar(); return; }
      var hay = root.textContent;
      var exact = cur.text;
      var idx = hay.indexOf(exact);
      var stored = exact;
      if (idx < 0) {
        stored = collapse(exact);
        idx = hay.indexOf(stored);
      }
      var d = state();
      var list = d.highlights[id] || [];
      if (act === "mark") {
        list = list.filter(function (x) { return x.text !== stored && x.text !== exact; });
        list.push({
          text: stored,
          prefix: idx >= 0 ? snippet(hay, idx, stored.length, true) : "",
          suffix: idx >= 0 ? snippet(hay, idx, stored.length, false) : ""
        });
      } else if (act === "clear") {
        list = list.filter(function (x) {
          return stored.indexOf(x.text) === -1 && x.text.indexOf(stored) === -1;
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


  function initTrailMoment() {
    var trail = document.querySelector(".page-essay .essay-trail");
    if (!trail) return;
    var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce || !("IntersectionObserver" in window)) {
      trail.classList.add("is-in");
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        trail.classList.add("is-in");
        io.disconnect();
      });
    }, { threshold: 0.4, rootMargin: "0px 0px -10% 0px" });
    io.observe(trail);
  }

  initProgressAndResume();
  initTrailMoment();
  initTocDrawer();
  initHomeResume();
  initHighlights();
})();
