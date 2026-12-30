    let lastData = null;

    const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[c]));

    const safeHref = (u) => {
      try {
        const parsed = new URL(u);
        return (parsed.protocol === "http:" || parsed.protocol === "https:") ? parsed.href : "#";
      } catch {
        return "#";
      }
    };

    document.querySelectorAll("[data-goal]").forEach((btn) => {
      btn.addEventListener("click", () => { document.getElementById("goal").value = btn.dataset.goal; });
    });
    document.querySelectorAll("[data-url]").forEach((btn) => {
      btn.addEventListener("click", () => { document.getElementById("urls").value = btn.dataset.url; });
    });

    document.querySelectorAll(".tab").forEach((t) => {
      t.addEventListener("click", () => {
        document.querySelectorAll(".tab").forEach((x) => { x.classList.remove("active"); x.setAttribute("aria-selected", "false"); });
        t.classList.add("active");
        t.setAttribute("aria-selected", "true");
        const key = t.dataset.tab;
        ["structured", "trace", "json"].forEach((k) => {
          document.getElementById("pane-" + k).classList.toggle("hidden", k !== key);
        });
      });
    });

    function showError(msg) {
      const box = document.getElementById("errBox");
      box.textContent = msg;
      box.style.display = "block";
    }
    function clearError() {
      document.getElementById("errBox").style.display = "none";
    }

    function renderResults(data) {
      lastData = data;
      document.getElementById("emptyState").classList.add("hidden");
      document.getElementById("resultState").classList.remove("hidden");

      const out = data.structured_output || {};
      const results = out.results || [];
      let totalEmails = 0, totalPrices = 0;
      results.forEach((r) => {
        totalEmails += (r.entities?.emails_found || []).length;
        totalPrices += (r.entities?.price_points || []).length;
      });

      const statusEl = document.getElementById("mStatus");
      statusEl.textContent = data.status === "completed" ? "Completed" : "Partial";
      statusEl.className = "v " + (data.status === "completed" ? "status-ok" : "status-warn");
      document.getElementById("mSources").textContent = out.sources_analyzed_count ?? results.length;
      document.getElementById("mTime").textContent = (data.execution_time_seconds ?? 0) + "s";
      document.getElementById("mCounts").textContent = `${totalEmails} / ${totalPrices}`;

      // Structured cards
      const sPane = document.getElementById("pane-structured");
      if (!results.length) {
        sPane.innerHTML = `<div class="empty"><p style="margin:0;">No pages could be fetched. Open <strong>Execution Trace</strong> to see why each URL failed or was blocked.</p></div>`;
      } else {
        sPane.innerHTML = results.map((r) => {
          const e = r.entities || {};
          const emails = (e.emails_found || []).map((x) => `<span class="tag em">${esc(x)}</span>`).join("") || `<span class="none">None found on page</span>`;
          const prices = (e.price_points || []).map((x) => `<span class="tag em">${esc(x)}</span>`).join("") || `<span class="none">None found on page</span>`;
          const topics = (e.key_topics || []).map((x) => `<span class="tag">${esc(x)}</span>`).join("") || `<span class="none">None extracted</span>`;
          const links = (r.high_signal_links || []).map((l) => `<li><a href="${esc(safeHref(l))}" target="_blank" rel="noreferrer">${esc(l)}</a></li>`).join("");
          return `
            <div class="site-block">
              <div class="site-head">
                <h3 class="site-title">${esc(r.page_title || "Untitled Page")}</h3>
                <a class="site-url" href="${esc(safeHref(r.source_url))}" target="_blank" rel="noreferrer">${esc(r.source_url)} ↗</a>
              </div>
              <p class="snippet">${esc(r.summary_snippet || "")}</p>
              <div class="kv-grid">
                <div class="kv-box"><h4>Public Emails</h4><div class="tags">${emails}</div></div>
                <div class="kv-box"><h4>Price Mentions</h4><div class="tags">${prices}</div></div>
              </div>
              <div class="kv-box" style="margin-top:12px;">
                <h4>Top Domain Keywords</h4>
                <div class="tags">${topics}</div>
              </div>
              ${links ? `<div class="kv-box" style="margin-top:12px;"><h4>Discovered High-Signal Links</h4><ul class="link-list">${links}</ul></div>` : ""}
            </div>
          `;
        }).join("");
      }

      // Execution trace
      const tPane = document.getElementById("pane-trace");
      tPane.innerHTML = (data.steps || []).map((s) => `
        <div class="step">
          <div class="step-num">${esc(s.step_number)}</div>
          <div>
            <div class="step-action ${s.action === "tool_error" ? "err-a" : ""}">${esc(s.action)}</div>
            <div class="step-target">${esc(s.target)}</div>
            <div class="step-obs">${esc(s.observation)}</div>
          </div>
        </div>
      `).join("");

      // Raw JSON
      document.getElementById("jsonPre").textContent = JSON.stringify(data, null, 2);
    }

    document.getElementById("scoutForm").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      clearError();
      const goal = document.getElementById("goal").value.trim();
      const rawUrls = document.getElementById("urls").value
        .split(/[\s,]+/)
        .map((u) => u.trim())
        .filter(Boolean);

      if (!rawUrls.length) return showError("Enter at least one http:// or https:// URL.");
      if (rawUrls.length > 5) return showError("Maximum 5 URLs allowed per run.");

      const btn = document.getElementById("runBtn");
      const label = document.getElementById("runLabel");
      btn.disabled = true;
      btn.classList.add("loading");
      label.textContent = "Scouting...";

      try {
        const res = await fetch("/api/v1/agent/run", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ goal, target_urls: rawUrls }),
        });
        const body = await res.json();
        if (!res.ok) {
          const msg = Array.isArray(body.detail)
            ? body.detail.map((d) => d.msg + (d.input ? `: ${d.input}` : "")).join(" · ")
            : (body.detail || `Request failed (HTTP ${res.status})`);
          throw new Error(msg);
        }
        renderResults(body);
      } catch (err) {
        showError(err.message || "Could not run Web Scout.");
      } finally {
        btn.disabled = false;
        btn.classList.remove("loading");
        label.textContent = "Run Web Scout";
      }
    });

    document.getElementById("copyBtn").addEventListener("click", async () => {
      if (!lastData) return;
      const b = document.getElementById("copyBtn");
      try {
        await navigator.clipboard.writeText(JSON.stringify(lastData, null, 2));
        b.textContent = "Copied!";
      } catch {
        b.textContent = "Copy failed";
      }
      setTimeout(() => { b.textContent = "Copy JSON"; }, 1400);
    });

    document.getElementById("dlBtn").addEventListener("click", () => {
      if (!lastData) return;
      const blob = new Blob([JSON.stringify(lastData, null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "web-scout-result.json";
      a.click();
      URL.revokeObjectURL(a.href);
    });


    fetch("/api/v1/health")
      .then((r) => (r.ok ? r.json() : null))
      .then((h) => {
        if (h && h.version) {
          const el = document.getElementById("appVersion");
          if (el) el.textContent = "v" + h.version;
        }
      })
      .catch(() => { /* keep default label */ });
