(function () {
  const form = document.getElementById("rec-form");
  const statusEl = document.getElementById("status");
  const summaryEl = document.getElementById("summary");
  const cardsEl = document.getElementById("cards");
  const debugEl = document.getElementById("debug");
  const submitBtn = document.getElementById("submit-btn");
  const resultsPanel = document.getElementById("results-panel");
  const locationList = document.getElementById("location-list");
  const locationHint = document.getElementById("location-hint");

  async function loadLocationOptions() {
    if (!locationList || !locationHint) return;
    try {
      const res = await fetch("/locations");
      if (!res.ok) throw new Error(String(res.status));
      const data = await res.json();
      locationList.innerHTML = "";
      for (const o of data.options || []) {
        const opt = document.createElement("option");
        opt.value = o;
        locationList.appendChild(opt);
      }
      if (data.truncated) {
        locationHint.textContent = `Showing ${data.options.length} of ${data.total_distinct} distinct areas/cities (cap in config: locations_max_options).`;
      } else {
        locationHint.textContent = `${data.total_distinct} distinct areas/cities from the loaded catalog slice (ingest_max_rows in config).`;
      }
    } catch (_e) {
      locationHint.textContent = "Could not load location suggestions — you can still type a city or area.";
    }
  }

  loadLocationOptions();
    resultsPanel.setAttribute("aria-busy", busy ? "true" : "false");
    submitBtn.disabled = busy;
  }

  function showSummary(text) {
    if (!text) {
      summaryEl.textContent = "";
      summaryEl.classList.add("hidden");
      summaryEl.hidden = true;
      return;
    }
    summaryEl.textContent = text;
    summaryEl.classList.remove("hidden");
    summaryEl.hidden = false;
  }

  function showDebug(obj) {
    if (!obj) {
      debugEl.textContent = "";
      debugEl.classList.add("hidden");
      debugEl.hidden = true;
      return;
    }
    debugEl.textContent = JSON.stringify(obj, null, 2);
    debugEl.classList.remove("hidden");
    debugEl.hidden = false;
  }

  function renderCards(items) {
    cardsEl.innerHTML = "";
    for (const it of items) {
      const li = document.createElement("li");
      li.className = "card";
      const title = document.createElement("h3");
      title.textContent = it.name;
      if (it.backfilled) {
        const b = document.createElement("span");
        b.className = "badge";
        b.textContent = "Backfilled";
        title.appendChild(b);
      }
      const meta = document.createElement("p");
      meta.className = "meta";
      const rating = it.aggregate_rating != null ? String(it.aggregate_rating) : "—";
      const cost = it.cost_for_two != null ? String(it.cost_for_two) : "—";
      meta.textContent = `${it.city}${it.area ? " · " + it.area : ""} · cuisines: ${(it.cuisines || []).join(", ") || "—"} · rating ${rating} · cost ${cost}`;
      const exp = document.createElement("p");
      exp.className = "explanation";
      exp.textContent = it.explanation || "";
      li.appendChild(title);
      li.appendChild(meta);
      li.appendChild(exp);
      cardsEl.appendChild(li);
    }
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(form);
    const cuisinesRaw = String(fd.get("cuisines") || "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const body = {
      location: String(fd.get("location") || "").trim(),
      budget_band: String(fd.get("budget_band") || "any"),
      cuisines: cuisinesRaw,
      min_rating: Number(fd.get("min_rating") || 0),
      free_text: String(fd.get("free_text") || "").trim() || null,
      top_k: Number(fd.get("top_k") || 8),
      debug: fd.get("debug") === "on",
    };

    setBusy(true);
    statusEl.textContent = "Loading…";
    statusEl.classList.remove("error");
    showSummary("");
    showDebug(null);
    cardsEl.innerHTML = "";

    try {
      const res = await fetch("/recommendations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await res.json();

      if (!res.ok) {
        statusEl.textContent = data.message || `Request failed (${res.status}).`;
        statusEl.classList.add("error");
        showSummary("");
        renderCards([]);
        showDebug(data.debug || null);
        return;
      }

      if (data.error_code === "NO_CANDIDATES" || (data.items && data.items.length === 0)) {
        statusEl.textContent =
          data.message || "No restaurants matched those filters. Try widening location or budget.";
        statusEl.classList.remove("error");
        renderCards([]);
        showSummary(data.summary || "");
        showDebug(data.debug || null);
        return;
      }

      if (data.ok === false && data.error_code) {
        statusEl.textContent = data.message || "Something went wrong.";
        statusEl.classList.add("error");
        renderCards([]);
        showSummary("");
        showDebug(data.debug || null);
        return;
      }

      statusEl.textContent = `Returned ${data.items.length} recommendation(s).`;
      statusEl.classList.remove("error");
      showSummary(data.summary || "");
      renderCards(data.items || []);
      showDebug(data.debug || null);
    } catch (err) {
      statusEl.textContent = "Network error — is the API running?";
      statusEl.classList.add("error");
      showSummary("");
      renderCards([]);
      showDebug({ error: String(err) });
    } finally {
      setBusy(false);
    }
  });
})();
