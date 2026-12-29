/* PhishGuard 2.1 — progressive, visibility-aware effects */
(() => {
  "use strict";
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const root = document.documentElement;

  /* ---------- theme toggle ---------- */
  function syncThemeButtons() {
    const light = root.getAttribute("data-theme") === "light";
    document.querySelectorAll("[data-theme-toggle]").forEach(btn => {
      btn.setAttribute("aria-pressed", String(light));
      btn.setAttribute("aria-label", light ? "Switch to dark theme" : "Switch to light theme");
      btn.title = light ? "Switch to dark theme" : "Switch to light theme";
      const label = btn.querySelector(".theme-label");
      if (label) label.textContent = light ? "Light" : "Dark";
    });
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", light ? "#f4f6ff" : "#070b1d");
  }

  document.querySelectorAll("[data-theme-toggle]").forEach(btn => {
    btn.addEventListener("click", () => {
      const light = root.getAttribute("data-theme") !== "light";
      if (light) root.setAttribute("data-theme", "light");
      else root.removeAttribute("data-theme");
      try { localStorage.setItem("pg-theme", light ? "light" : "dark"); } catch (_) {}
      syncThemeButtons();
      // Re-render canvas colors on theme change
      document.dispatchEvent(new CustomEvent("pg:themechange", { detail: { light } }));
    });
  });
  // system preference change should only apply if the user hasn't chosen
  matchMedia("(prefers-color-scheme: light)").addEventListener?.("change", e => {
    let stored = null;
    try { stored = localStorage.getItem("pg-theme"); } catch (_) {}
    if (stored) return;
    if (e.matches) root.setAttribute("data-theme", "light");
    else root.removeAttribute("data-theme");
    syncThemeButtons();
    document.dispatchEvent(new CustomEvent("pg:themechange", { detail: { light: e.matches } }));
  });
  syncThemeButtons();

  /* ---------- count up ---------- */
  function countUp(end, draw, ms = 1100) {
    if (calm || !end) return draw(end);
    let start;
    requestAnimationFrame(function step(t) {
      start ??= t;
      const k = Math.min((t - start) / ms, 1);
      const eased = 1 - Math.pow(1 - k, 3);
      draw(Math.round(end * eased));
      if (k < 1) requestAnimationFrame(step);
    });
  }

  /* ---------- dial ---------- */
  const dial = document.querySelector(".dial");
  if (dial) {
    const num = dial.querySelector("span");
    const target = +num.textContent || 0;
    countUp(target, v => {
      num.textContent = v;
      dial.style.setProperty("--p", v);
    });
  }

  /* ---------- stat counters ---------- */
  document.querySelectorAll("[data-count]").forEach(b => {
    const target = +b.dataset.count || 0;
    if (target) countUp(target, v => (b.textContent = v));
  });

  /* ---------- scroll reveal ---------- */
  const reveals = document.querySelectorAll(".reveal");
  if (reveals.length && "IntersectionObserver" in window) {
    const io = new IntersectionObserver(
      entries => {
        for (const e of entries) {
          if (e.isIntersecting) {
            e.target.classList.add("in");
            io.unobserve(e.target);
          }
        }
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.1 }
    );
    reveals.forEach(el => io.observe(el));
  } else {
    reveals.forEach(el => el.classList.add("in"));
  }

  /* ---------- spotlight + 3D tilt ---------- */
  const tiltables = document.querySelectorAll(".link, .tilt");
  tiltables.forEach(card => {
    let raf = 0;
    card.addEventListener(
      "pointermove",
      e => {
        if (raf) return;
        raf = requestAnimationFrame(() => {
          raf = 0;
          const r = card.getBoundingClientRect();
          const x = e.clientX - r.left;
          const y = e.clientY - r.top;
          card.style.setProperty("--x", x + "px");
          card.style.setProperty("--y", y + "px");
          if (!calm && r.width > 300) {
            const rx = ((y / r.height) - 0.5) * -4;
            const ry = ((x / r.width) - 0.5) * 4;
            card.style.transform = `perspective(900px) rotateX(${rx}deg) rotateY(${ry}deg)`;
          }
        });
      },
      { passive: true }
    );
    card.addEventListener("pointerleave", () => {
      card.style.transform = "";
    });
  });

  /* ---------- magnetic primary buttons ---------- */
  if (!calm) {
    document.querySelectorAll(".magnetic").forEach(btn => {
      btn.addEventListener("pointermove", e => {
        const r = btn.getBoundingClientRect();
        const x = (e.clientX - r.left - r.width / 2) * 0.18;
        const y = (e.clientY - r.top - r.height / 2) * 0.18;
        btn.style.transform = `translate(${x}px, ${y}px)`;
      });
      btn.addEventListener("pointerleave", () => {
        btn.style.transform = "";
      });
    });
  }

  /* ---------- anatomy: single delegated handler + arrow keys ---------- */
  document.querySelectorAll("[data-anatomy]").forEach(group => {
    const parts = [...group.querySelectorAll("button[data-tip]")];
    const tip = document.getElementById("tip");
    function select(btn) {
      parts.forEach(b => {
        const on = b === btn;
        b.classList.toggle("on", on);
        b.setAttribute("aria-pressed", String(on));
      });
      if (tip) tip.innerHTML = btn.dataset.tip;
    }
    parts.forEach((b, i) => {
      b.setAttribute("aria-pressed", "false");
      b.addEventListener("click", () => select(b));
      b.addEventListener("keydown", e => {
        if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
          e.preventDefault();
          const next = parts[(i + (e.key === "ArrowRight" ? 1 : -1) + parts.length) % parts.length];
          next.focus();
          select(next);
        }
      });
    });
  });

  /* ---------- radar overlay on submit ---------- */
  const form = document.getElementById("scan-form");
  form?.addEventListener("submit", e => {
    const url = form.querySelector("textarea")?.value.trim() || "";
    if (!url) return;
    const o = document.createElement("div");
    o.className = "overlay";
    o.setAttribute("role", "status");
    o.setAttribute("aria-live", "polite");
    o.innerHTML = '<div class="radar" aria-hidden="true"></div><p>Scanning your links…</p>';
    document.body.append(o);
    setTimeout(() => o.remove(), 8000);
  });

  /* ---------- row delete: animate out, then submit ---------- */
  document.querySelectorAll("[data-row-delete]").forEach(form => {
    form.addEventListener("submit", e => {
      // The user already confirmed via inline confirm().
      // Animate the row out, then let the form submit for real.
      const row = form.closest("tr");
      if (!row) return;
      if (calm) return; // no animation, just submit
      e.preventDefault();
      row.classList.add("removing");
      const done = () => form.submit();
      // Use the transitionend of opacity, fall back to timeout
      let fired = false;
      const go = () => { if (fired) return; fired = true; done(); };
      row.addEventListener("transitionend", go, { once: true });
      setTimeout(go, 400);
    });
  });

  /* ---------- page show (bfcache) ---------- */
  addEventListener("pageshow", e => {
    if (e.persisted) location.reload();
  });

  /* ---------- particle network (DPR + visibility + theme aware) ---------- */
  const canvas = document.getElementById("net");
  if (!canvas) return;
  const ctx = canvas.getContext("2d", { alpha: true });
  let dots = [];
  let dpr = Math.min(devicePixelRatio || 1, 2);
  let running = !document.hidden;
  const mouse = { x: -9999, y: -9999 };
  let palette = { dot: "rgba(90,180,255,.85)", line: "rgba(90,170,255," };

  function syncPalette() {
    const light = root.getAttribute("data-theme") === "light";
    palette = light
      ? { dot: "rgba(20,90,200,.75)", line: "rgba(20,90,200," }
      : { dot: "rgba(90,180,255,.85)", line: "rgba(90,170,255," };
  }
  document.addEventListener("pg:themechange", () => { syncPalette(); draw(); });
  syncPalette();

  function resize() {
    dpr = Math.min(devicePixelRatio || 1, 2);
    canvas.width = innerWidth * dpr;
    canvas.height = innerHeight * dpr;
    canvas.style.width = innerWidth + "px";
    canvas.style.height = innerHeight + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const count = Math.min(70, Math.floor(innerWidth / 18));
    dots = Array.from({ length: count }, () => ({
      x: Math.random() * innerWidth,
      y: Math.random() * innerHeight,
      dx: (Math.random() - 0.5) * 0.35,
      dy: (Math.random() - 0.5) * 0.35,
    }));
    if (calm || !running) draw();
  }

  function line(a, b, max) {
    const dx = a.x - b.x;
    const dy = a.y - b.y;
    const d = Math.hypot(dx, dy);
    if (d > max) return;
    ctx.strokeStyle = palette.line + (1 - d / max) * 0.28 + ")";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(a.x, a.y);
    ctx.lineTo(b.x, b.y);
    ctx.stroke();
  }

  function draw() {
    ctx.clearRect(0, 0, innerWidth, innerHeight);
    ctx.fillStyle = palette.dot;
    for (let i = 0; i < dots.length; i++) {
      const p = dots[i];
      if (!calm) {
        p.x += p.dx;
        p.y += p.dy;
        if (p.x < 0 || p.x > innerWidth) p.dx *= -1;
        if (p.y < 0 || p.y > innerHeight) p.dy *= -1;
      }
      ctx.fillRect(p.x, p.y, 1.6, 1.6);
      for (let j = i + 1; j < dots.length; j++) line(p, dots[j], 130);
      line(p, mouse, 190);
    }
  }

  let raf = 0;
  function loop() {
    if (!running) return;
    draw();
    raf = requestAnimationFrame(loop);
  }

  addEventListener("resize", resize, { passive: true });
  addEventListener("pointermove", e => {
    mouse.x = e.clientX;
    mouse.y = e.clientY;
  }, { passive: true });
  document.addEventListener("visibilitychange", () => {
    running = !document.hidden && !calm;
    if (running) loop();
    else cancelAnimationFrame(raf);
  });

  resize();
  if (!calm) loop();
})();
