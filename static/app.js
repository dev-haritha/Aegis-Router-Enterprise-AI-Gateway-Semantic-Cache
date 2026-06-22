/* ═══════════════════════════════════════════════════════════════
   Aegis-Router — Dashboard Frontend Logic
   Handles API calls, real-time stats, and interactive UI updates.
   ═══════════════════════════════════════════════════════════════ */

(function () {
    "use strict";

    // ── DOM References ─────────────────────────────────────────
    const promptInput     = document.getElementById("prompt-input");
    const sendBtn         = document.getElementById("send-btn");
    const btnText         = sendBtn.querySelector(".btn-text");
    const btnLoader       = sendBtn.querySelector(".btn-loader");
    const responseArea    = document.getElementById("response-area");
    const routeBadge      = document.getElementById("route-badge");
    const respModel       = document.getElementById("resp-model");
    const respLatency     = document.getElementById("resp-latency");
    const respConfidence  = document.getElementById("resp-confidence");
    const responseBody    = document.getElementById("response-body");
    const logEntries      = document.getElementById("log-entries");
    const clearLogBtn     = document.getElementById("clear-log-btn");
    const systemStatus    = document.getElementById("system-status");
    const statusText      = systemStatus.querySelector(".status-text");
    const versionBadge    = document.getElementById("version-badge");

    // Metric elements
    const totalQueriesEl  = document.getElementById("total-queries");
    const cacheHitRateEl  = document.getElementById("cache-hit-rate");
    const avgLatencyEl    = document.getElementById("avg-latency");
    const costSavingsEl   = document.getElementById("cost-savings");
    const tokensSavedEl   = document.getElementById("tokens-saved");

    // Route distribution
    const cacheCountEl = document.getElementById("cache-count");
    const localCountEl = document.getElementById("local-count");
    const cloudCountEl = document.getElementById("cloud-count");
    const cacheBar     = document.getElementById("cache-bar");
    const localBar     = document.getElementById("local-bar");
    const cloudBar     = document.getElementById("cloud-bar");

    // Health indicators
    const healthRedis   = document.getElementById("health-redis").querySelector(".health-indicator");
    const healthOllama  = document.getElementById("health-ollama").querySelector(".health-indicator");
    const healthOpenai  = document.getElementById("health-openai").querySelector(".health-indicator");
    const healthRouter  = document.getElementById("health-router").querySelector(".health-indicator");

    // ── State ──────────────────────────────────────────────────
    let isLoading = false;
    let requestLog = JSON.parse(localStorage.getItem("aegis-log") || "[]");

    // ── API Helpers ────────────────────────────────────────────
    const API_BASE = "";

    async function apiPost(path, body) {
        const res = await fetch(`${API_BASE}${path}`, {
            method: "POST",
            headers: { 
                "Content-Type": "application/json",
                "X-API-Key": "aegis-default-secret-key" // Required by the backend
            },
            body: JSON.stringify(body),
        });
        if (!res.ok) {
            const err = await res.json().catch(() => ({ detail: res.statusText }));
            throw new Error(err.detail || `HTTP ${res.status}`);
        }
        return res.json();
    }

    async function apiGet(path) {
        const res = await fetch(`${API_BASE}${path}`);
        if (!res.ok) return null;
        return res.json();
    }

    // ── Animated Counter ───────────────────────────────────────
    function animateValue(el, newValue, prefix = "", suffix = "") {
        const current = parseFloat(el.textContent.replace(/[^0-9.\-]/g, "")) || 0;
        const target = parseFloat(newValue) || 0;
        if (current === target) return;

        const duration = 500;
        const startTime = performance.now();

        function update(now) {
            const elapsed = now - startTime;
            const progress = Math.min(elapsed / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3); // easeOutCubic
            const value = current + (target - current) * eased;

            if (prefix === "$") {
                el.textContent = prefix + value.toFixed(4) + suffix;
            } else if (Number.isInteger(target)) {
                el.textContent = prefix + Math.round(value) + suffix;
            } else {
                el.textContent = prefix + value.toFixed(1) + suffix;
            }

            if (progress < 1) requestAnimationFrame(update);
        }

        requestAnimationFrame(update);
    }

    // ── Update Stats ───────────────────────────────────────────
    async function refreshStats() {
        const stats = await apiGet("/api/stats");
        if (!stats) return;

        animateValue(totalQueriesEl, stats.total_queries);
        animateValue(cacheHitRateEl, stats.hit_rate, "", "%");
        animateValue(avgLatencyEl, stats.avg_latency_ms, "", "ms");

        // Cost savings tracking
        animateValue(costSavingsEl, stats.cost_saved_usd, "$");
        if (tokensSavedEl) {
            tokensSavedEl.textContent = stats.tokens_saved.toLocaleString() + " tokens";
        }

        // Route distribution bars
        const total = Math.max(stats.total_queries, 1);
        const cacheHits = stats.cache_hits;
        const localRoutes = stats.local_routes;
        const cloudRoutes = stats.cloud_routes;

        cacheCountEl.textContent = cacheHits;
        localCountEl.textContent = localRoutes;
        cloudCountEl.textContent = cloudRoutes;

        const totalAll = cacheHits + localRoutes + cloudRoutes || 1;
        cacheBar.style.width = `${(cacheHits / totalAll) * 100}%`;
        localBar.style.width = `${(localRoutes / totalAll) * 100}%`;
        cloudBar.style.width = `${(cloudRoutes / totalAll) * 100}%`;
    }

    // ── Update Health ──────────────────────────────────────────
    async function refreshHealth() {
        const health = await apiGet("/api/health");
        if (!health) {
            systemStatus.className = "status-pill";
            statusText.textContent = "Offline";
            [healthRedis, healthOllama, healthOpenai, healthRouter].forEach(
                (el) => { el.className = "health-indicator offline"; }
            );
            return;
        }

        // Update indicators
        healthRedis.className  = `health-indicator ${health.redis ? "online" : "offline"}`;
        healthOllama.className = `health-indicator ${health.ollama ? "online" : "offline"}`;
        healthOpenai.className = `health-indicator ${health.openai_configured ? "online" : "warning"}`;
        healthRouter.className = `health-indicator ${health.status !== "offline" ? "online" : "offline"}`;

        // Overall status pill
        if (health.status === "healthy") {
            systemStatus.className = "status-pill healthy";
            statusText.textContent = "All Systems Online";
        } else {
            systemStatus.className = "status-pill degraded";
            statusText.textContent = "Degraded";
        }

        versionBadge.textContent = `v${health.version}`;
    }

    // ── Render Log ─────────────────────────────────────────────
    function renderLog() {
        if (requestLog.length === 0) {
            logEntries.innerHTML = '<div class="log-empty">No queries yet. Send your first prompt!</div>';
            return;
        }

        logEntries.innerHTML = "";
        // Show newest first, max 50
        const entries = requestLog.slice(-50).reverse();
        for (const entry of entries) {
            const div = document.createElement("div");
            div.className = "log-entry";
            div.innerHTML = `
                <span class="log-route-dot ${entry.route}"></span>
                <span class="log-prompt" title="${escapeHtml(entry.prompt)}">${escapeHtml(entry.prompt)}</span>
                <span class="log-meta">
                    <span>${entry.latency}ms</span>
                    <span>${entry.route}</span>
                </span>
            `;
            logEntries.appendChild(div);
        }
    }

    function addToLog(prompt, route, latency) {
        requestLog.push({
            prompt: prompt.slice(0, 200),
            route,
            latency: Math.round(latency),
            time: new Date().toISOString(),
        });

        // Keep max 100 entries
        if (requestLog.length > 100) {
            requestLog = requestLog.slice(-100);
        }

        localStorage.setItem("aegis-log", JSON.stringify(requestLog));
        renderLog();
    }

    // ── Send Query ─────────────────────────────────────────────
    async function sendQuery() {
        const prompt = promptInput.value.trim();
        if (!prompt || isLoading) return;

        isLoading = true;
        sendBtn.disabled = true;
        btnText.hidden = true;
        btnLoader.hidden = false;
        responseArea.hidden = true;

        try {
            const data = await apiPost("/api/query", { prompt });

            // Display response
            responseArea.hidden = false;

            // Route badge
            routeBadge.textContent = getRouteLabel(data.route);
            routeBadge.className = `route-badge ${data.route}`;

            // Meta
            respModel.textContent = `model: ${data.model}`;
            respLatency.textContent = `${data.latency_ms.toFixed(1)}ms`;
            respConfidence.textContent = data.confidence != null
                ? `conf: ${(data.confidence * 100).toFixed(1)}%`
                : "";

            // Response text
            responseBody.textContent = data.response;

            // Log & stats
            addToLog(prompt, data.route, data.latency_ms);
            refreshStats();

        } catch (err) {
            responseArea.hidden = false;
            routeBadge.textContent = "ERROR";
            routeBadge.className = "route-badge";
            routeBadge.style.background = "var(--red)";
            routeBadge.style.color = "white";
            respModel.textContent = "";
            respLatency.textContent = "";
            respConfidence.textContent = "";
            responseBody.textContent = `Error: ${err.message}`;
        } finally {
            isLoading = false;
            sendBtn.disabled = false;
            btnText.hidden = false;
            btnLoader.hidden = true;
        }
    }

    function getRouteLabel(route) {
        switch (route) {
            case "cache": return "⚡ Cache";
            case "local": return "🔵 Local";
            case "cloud": return "🟣 Cloud";
            default:      return route;
        }
    }

    // ── Utility ────────────────────────────────────────────────
    function escapeHtml(str) {
        const div = document.createElement("div");
        div.textContent = str;
        return div.innerHTML;
    }

    // ── Event Listeners ────────────────────────────────────────
    sendBtn.addEventListener("click", sendQuery);

    promptInput.addEventListener("keydown", (e) => {
        if (e.ctrlKey && e.key === "Enter") {
            e.preventDefault();
            sendQuery();
        }
    });

    clearLogBtn.addEventListener("click", () => {
        requestLog = [];
        localStorage.removeItem("aegis-log");
        renderLog();
    });

    // ── Initialization ─────────────────────────────────────────
    renderLog();
    refreshHealth();
    refreshStats();

    // Poll every 5 seconds
    setInterval(() => {
        refreshHealth();
        refreshStats();
    }, 5000);

})();
