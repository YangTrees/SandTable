(function () {
  "use strict";

  if (window.__sandplayPositiveReportUI) return;
  window.__sandplayPositiveReportUI = true;

  var API_BASE = (location.protocol.indexOf("http") === 0
    ? location.origin + "/api/v1"
    : "http://127.0.0.1:8000/api/v1").replace(/\/$/, "");

  var state = {
    history: null,
    historyLoading: false,
    historyError: "",
    view: "list",
    detail: null,
    detailLoading: false,
    detailError: "",
    lastPositive: null,
    inlineTimer: 0,
    modal: null,
    historyRequested: false,
  };

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function getToken() {
    if (window.SandplayAuth && typeof window.SandplayAuth.getToken === "function") {
      return window.SandplayAuth.getToken() || "";
    }
    return localStorage.getItem("sandplay_student_token") || "";
  }

  function injectStyle() {
    if (document.getElementById("spr-style")) return;
    var style = document.createElement("style");
    style.id = "spr-style";
    style.textContent = [
      ".spr-fab{position:fixed;right:24px;bottom:24px;z-index:2147483000;display:flex;align-items:center;gap:9px;border:1px solid rgba(255,255,255,.2);border-radius:999px;padding:12px 18px;background:linear-gradient(135deg,#173f38,#0f2b28);color:#fff;box-shadow:0 14px 34px rgba(12,36,31,.24);font:600 14px/1.2 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;cursor:pointer;transition:transform .2s ease,box-shadow .2s ease}",
      ".spr-fab:hover{transform:translateY(-2px);box-shadow:0 18px 40px rgba(12,36,31,.3)}",
      ".spr-fab-badge{display:none;min-width:20px;height:20px;padding:0 6px;border-radius:999px;background:#e8c87e;color:#102522;font-size:11px;line-height:20px;text-align:center}",
      ".spr-overlay{position:fixed;inset:0;z-index:2147483001;display:flex;align-items:center;justify-content:center;padding:18px;background:rgba(10,24,22,.55);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px)}",
      ".spr-modal{width:min(920px,100%);max-height:92vh;overflow:auto;border-radius:24px;background:#fbfaf6;color:#17302b;box-shadow:0 30px 90px rgba(5,20,17,.35);border:1px solid rgba(255,255,255,.65)}",
      ".spr-modal-head{display:flex;gap:18px;align-items:flex-start;justify-content:space-between;padding:24px 28px 16px;position:sticky;top:0;z-index:2;background:rgba(251,250,246,.94);backdrop-filter:blur(10px);border-bottom:1px solid rgba(22,58,51,.08)}",
      ".spr-modal-kicker{font:700 11px/1.3 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;letter-spacing:.12em;color:#8a6a2f;margin-bottom:7px}",
      ".spr-modal-title{margin:0;font:700 24px/1.28 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;color:#14352e}",
      ".spr-modal-sub{margin:8px 0 0;font:400 13px/1.7 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;color:#5d706b}",
      ".spr-close{border:0;background:#e9eee8;color:#21453d;width:36px;height:36px;border-radius:999px;font-size:20px;line-height:1;cursor:pointer;flex:0 0 auto}",
      ".spr-modal-body{padding:8px 28px 28px}",
      ".spr-list{display:flex;flex-direction:column;gap:12px}",
      ".spr-history-item{display:grid;grid-template-columns:1fr auto;gap:14px;align-items:center;padding:16px 18px;border:1px solid #dbe6df;border-radius:16px;background:#fff;cursor:pointer;transition:border-color .2s,transform .2s}",
      ".spr-history-item:hover{border-color:#9fb9ad;transform:translateY(-1px)}",
      ".spr-history-item.is-disabled{cursor:default;opacity:.72}",
      ".spr-history-item.is-disabled:hover{transform:none;border-color:#dbe6df}",
      ".spr-history-date{font:500 12px/1.4 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;color:#70817b;margin-bottom:5px}",
      ".spr-history-headline{font:600 16px/1.55 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;color:#183c34}",
      ".spr-history-meta{margin-top:6px;font:400 12px/1.5 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;color:#7b8d87}",
      ".spr-status{display:inline-flex;align-items:center;justify-content:center;min-width:68px;padding:7px 10px;border-radius:999px;font:600 12px/1.3 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif}",
      ".spr-status-completed{background:#e4f0e8;color:#1f5f4d}",
      ".spr-status-running{background:#f4ead4;color:#755817}",
      ".spr-status-failed{background:#f6e4df;color:#8b3c2f}",
      ".spr-empty{padding:42px 24px;text-align:center;border:1px dashed #cbd9d2;border-radius:18px;background:#fff;color:#62756e}",
      ".spr-inline-report{margin:0 0 18px;padding:22px;border:1px solid #dde7e1;border-radius:18px;background:#fbfaf6}",
      ".student-report{display:none!important}",
      ".spr-report{padding:2px 0 0}",
      ".spr-report-kicker{font:700 11px/1.3 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;letter-spacing:.12em;color:#93712f;margin-bottom:10px}",
      ".spr-report-title{margin:0;font:700 clamp(24px,3vw,34px)/1.28 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;color:#153a32}",
      ".spr-report-intro{margin:12px 0 0;font:400 14px/1.8 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;color:#526964}",
      ".spr-report-meta{display:flex;flex-wrap:wrap;gap:12px;margin-top:12px;color:#84938e;font:500 12px/1.5 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif}",
      ".spr-highlights{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px;margin:20px 0 24px}",
      ".spr-highlight{padding:14px 15px;border-radius:14px;background:#f3f0e8;border:1px solid #e6dfd0}",
      ".spr-highlight small{display:block;font:600 11px/1.4 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;letter-spacing:.04em;color:#8a774c;margin-bottom:4px}",
      ".spr-highlight strong{display:block;font:600 14px/1.6 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;color:#23473f}",
      ".spr-section{margin:22px 0;padding:18px 20px;border-radius:18px;background:#fff;border:1px solid #e0e9e3}",
      ".spr-section h4{margin:0;font:700 17px/1.4 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;color:#183d35}",
      ".spr-section-note{margin:4px 0 12px;font:400 12px/1.6 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;color:#7a8d86}",
      ".spr-item{display:grid;grid-template-columns:8px 1fr;gap:10px;padding:9px 0;border-top:1px dashed #e3ebe6}",
      ".spr-item:first-child{border-top:0;padding-top:0}",
      ".spr-item-dot{width:8px;height:8px;margin-top:8px;border-radius:50%;background:#9bbfa7}",
      ".spr-item-title{font:600 13px/1.5 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;color:#264d43;margin-bottom:2px}",
      ".spr-item-detail{font:400 13px/1.75 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;color:#5c7069}",
      ".spr-affirmation{margin:22px 0;padding:18px 20px;border-radius:18px;background:linear-gradient(135deg,#183c34,#28584a);color:#fff;font:500 15px/1.8 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif}",
      ".spr-disclaimer{margin:16px 0 0;padding-top:14px;border-top:1px solid #e4ebe7;font:400 11px/1.7 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;color:#899891}",
      ".spr-inline-actions{display:flex;gap:10px;margin-top:16px;flex-wrap:wrap}",
      ".spr-btn{border:0;border-radius:999px;padding:10px 16px;background:#1d4a3f;color:#fff;font:600 13px/1.2 -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;cursor:pointer}",
      ".spr-btn-ghost{background:#eef2ed;color:#285044}",
      ".spr-loading{padding:34px 10px;text-align:center;color:#61746d}",
      "@media (max-width:640px){.spr-fab{right:14px;bottom:14px;padding:10px 14px}.spr-overlay{padding:10px}.spr-modal{max-height:96vh;border-radius:18px}.spr-modal-head{padding:18px 18px 12px}.spr-modal-body{padding:6px 18px 22px}.spr-highlights{grid-template-columns:1fr 1fr}}",
    ].join("\n");
    document.head.appendChild(style);
  }

  function ensureFab() {
    var existing = document.getElementById("spr-fab");
    if (existing) return existing;
    var button = el("button", "spr-fab");
    button.id = "spr-fab";
    button.type = "button";
    button.setAttribute("aria-label", "查看我的往期成长报告");
    button.appendChild(el("span", "", "我的成长报告"));
    var badge = el("span", "spr-fab-badge");
    badge.id = "spr-fab-badge";
    button.appendChild(badge);
    button.addEventListener("click", openHistory);
    document.body.appendChild(button);
    return button;
  }

  function syncAuth() {
    var fab = ensureFab();
    var signedIn = Boolean(getToken());
    fab.style.display = signedIn ? "flex" : "none";
    if (!signedIn) {
      state.historyRequested = false;
      state.history = null;
      state.lastPositive = null;
      updateBadge(0);
      closeModal();
    } else if (!state.historyRequested) {
      state.historyRequested = true;
      loadHistory();
    }
    return signedIn;
  }

  function formatDate(value) {
    if (!value) return "";
    var date = new Date(value);
    if (Number.isNaN(date.getTime())) return String(value);
    return date.toLocaleString("zh-CN", {
      year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", minute: "2-digit",
    });
  }

  function api(path) {
    var token = getToken();
    if (!token) return Promise.reject(new Error("登录已失效，请重新登录"));
    return fetch(API_BASE + path, {
      method: "GET",
      headers: { "Authorization": "Bearer " + token, "Accept": "application/json" },
      cache: "no-store",
    }).then(function (response) {
      if (!response.ok) {
        return response.json().catch(function () { return {}; }).then(function (body) {
          throw new Error(body.detail || body.message || "请求失败（HTTP " + response.status + "）");
        });
      }
      return response.json();
    }).then(function (body) {
      return body && body.data ? body.data : body;
    });
  }

  function statusClass(status) {
    if (status === "completed") return "spr-status-completed";
    if (status === "failed") return "spr-status-failed";
    return "spr-status-running";
  }

  function updateBadge(count) {
    var badge = document.getElementById("spr-fab-badge");
    if (!badge) return;
    if (count > 0) {
      badge.style.display = "inline-block";
      badge.textContent = String(count);
    } else {
      badge.style.display = "none";
    }
  }

  function closeModal() {
    if (state.modal && state.modal.parentNode) state.modal.parentNode.removeChild(state.modal);
    state.modal = null;
    state.view = "list";
    state.detail = null;
    state.detailLoading = false;
    state.detailError = "";
  }

  function showModal() {
    if (state.modal) return state.modal;
    var overlay = el("div", "spr-overlay");
    overlay.id = "spr-overlay";
    var modal = el("div", "spr-modal");
    modal.setAttribute("role", "dialog");
    modal.setAttribute("aria-modal", "true");
    overlay.appendChild(modal);
    overlay.addEventListener("click", function (event) {
      if (event.target === overlay) closeModal();
    });
    document.body.appendChild(overlay);
    state.modal = overlay;
    return overlay;
  }

  function modalHeader(title, subtitle, onBack) {
    var head = el("div", "spr-modal-head");
    var copy = el("div");
    copy.appendChild(el("div", "spr-modal-kicker", "YOUR GROWTH / 你的成长"));
    copy.appendChild(el("h3", "spr-modal-title", title));
    if (subtitle) copy.appendChild(el("p", "spr-modal-sub", subtitle));
    head.appendChild(copy);
    var actions = el("div");
    actions.style.display = "flex";
    actions.style.gap = "8px";
    if (onBack) {
      var back = el("button", "spr-btn spr-btn-ghost", "返回列表");
      back.type = "button";
      back.addEventListener("click", onBack);
      actions.appendChild(back);
    }
    var close = el("button", "spr-close", "×");
    close.type = "button";
    close.setAttribute("aria-label", "关闭");
    close.addEventListener("click", closeModal);
    actions.appendChild(close);
    head.appendChild(actions);
    return head;
  }

  function renderLoading(container, text) {
    container.appendChild(el("div", "spr-loading", text || "正在加载…"));
  }

  function renderError(container, message) {
    var box = el("div", "spr-empty");
    box.appendChild(el("strong", "", "暂时没能加载"));
    box.appendChild(el("p", "", message || "请稍后再试"));
    container.appendChild(box);
  }

  function openHistory() {
    if (!getToken()) return;
    var overlay = showModal();
    var modal = overlay.firstChild;
    modal.innerHTML = "";
    var body = el("div", "spr-modal-body");
    modal.appendChild(modalHeader("我的成长报告", "这里只有你自己的积极心理学反馈，按时间从新到旧。", null));
    modal.appendChild(body);
    state.view = "list";
    state.detail = null;
    renderHistory(body);
    if (!state.history && !state.historyLoading) loadHistory();
  }

  function loadHistory() {
    state.historyLoading = true;
    state.historyError = "";
    if (state.modal && state.view === "list") {
      var body = state.modal.querySelector(".spr-modal-body");
      if (body) {
        body.innerHTML = "";
        renderLoading(body, "正在整理你的往期报告…");
      }
    }
    api("/workbench/reports").then(function (data) {
      state.history = data;
      state.historyLoading = false;
      updateBadge(Number(data && data.completed) || 0);
      if (state.modal && state.view === "list") renderHistory(state.modal.querySelector(".spr-modal-body"));
    }).catch(function (error) {
      state.historyLoading = false;
      state.historyError = error.message || "加载失败";
      if (state.modal && state.view === "list") {
        var body = state.modal.querySelector(".spr-modal-body");
        if (body) {
          body.innerHTML = "";
          renderError(body, state.historyError);
        }
      }
    });
  }

  function renderHistory(body) {
    if (!body) return;
    body.innerHTML = "";
    if (!state.history) {
      renderLoading(body, "正在整理你的往期报告…");
      return;
    }
    var items = (state.history && state.history.items) || [];
    if (!items.length) {
      var empty = el("div", "spr-empty");
      empty.appendChild(el("strong", "", "还没有往期报告"));
      empty.appendChild(el("p", "", "完成一次沙盘并等报告生成后，这里就会出现你的成长记录。"));
      body.appendChild(empty);
      return;
    }
    var list = el("div", "spr-list");
    items.forEach(function (item) {
      var ready = Boolean(item.report_ready);
      var row = el("div", "spr-history-item" + (ready ? "" : " is-disabled"));
      var copy = el("div");
      copy.appendChild(el("div", "spr-history-date", formatDate(item.created_at)));
      copy.appendChild(el("div", "spr-history-headline", item.headline || "这次沙盘作品已提交。"));
      var meta = [];
      if (item.report_no) meta.push("报告编号 " + item.report_no);
      if (item.representative_item_name) meta.push("核心意象「" + item.representative_item_name + "」");
      if (meta.length) copy.appendChild(el("div", "spr-history-meta", meta.join(" · ")));
      row.appendChild(copy);
      row.appendChild(el("span", "spr-status " + statusClass(item.status), item.status_label || "未知"));
      if (ready) {
        row.addEventListener("click", function () { openDetail(item.assessment_id); });
      }
      list.appendChild(row);
    });
    body.appendChild(list);
  }

  function openDetail(assessmentId) {
    state.view = "detail";
    state.detail = null;
    state.detailLoading = true;
    state.detailError = "";
    var overlay = state.modal || showModal();
    var modal = overlay.firstChild;
    modal.innerHTML = "";
    var body = el("div", "spr-modal-body");
    modal.appendChild(modalHeader("你的成长报告", "从作品里，看见你已经拥有的力量。", openHistory));
    modal.appendChild(body);
    renderLoading(body, "正在翻开这份报告…");
    api("/workbench/reports/" + encodeURIComponent(assessmentId)).then(function (data) {
      state.detailLoading = false;
      state.detail = data && data.positive_report ? data.positive_report : null;
      body.innerHTML = "";
      if (!state.detail) {
        renderError(body, "这份报告内容暂不可读");
        return;
      }
      body.appendChild(renderReport(state.detail, false));
    }).catch(function (error) {
      state.detailLoading = false;
      state.detailError = error.message || "加载失败";
      body.innerHTML = "";
      renderError(body, state.detailError);
    });
  }

  function renderReport(report, inline) {
    var wrap = el("div", inline ? "spr-inline-report" : "");
    var card = el("div", "spr-report");
    wrap.appendChild(card);

    card.appendChild(el("div", "spr-report-kicker", report.kicker || "POSITIVE PSYCHOLOGY / 积极心理学成长报告"));
    card.appendChild(el("h4", "spr-report-title", report.headline || "你的成长报告"));
    if (report.intro) card.appendChild(el("p", "spr-report-intro", report.intro));
    var meta = [];
    if (report.created_at) meta.push(formatDate(report.created_at));
    if (report.report_no) meta.push("报告编号 " + report.report_no);
    if (meta.length) {
      var metaRow = el("div", "spr-report-meta");
      meta.forEach(function (value) { metaRow.appendChild(el("span", "", value)); });
      card.appendChild(metaRow);
    }

    var highlights = report.highlights || [];
    if (highlights.length) {
      var grid = el("div", "spr-highlights");
      highlights.forEach(function (item) {
        var tile = el("div", "spr-highlight");
        tile.appendChild(el("small", "", item.label || ""));
        tile.appendChild(el("strong", "", item.value || ""));
        grid.appendChild(tile);
      });
      card.appendChild(grid);
    }

    (report.sections || []).forEach(function (section) {
      if (!section || !section.items || !section.items.length) return;
      var box = el("section", "spr-section");
      box.appendChild(el("h4", "", section.title || ""));
      if (section.note) box.appendChild(el("p", "spr-section-note", section.note));
      section.items.forEach(function (item) {
        var row = el("div", "spr-item");
        row.appendChild(el("span", "spr-item-dot"));
        var copy = el("div");
        if (item.title) copy.appendChild(el("div", "spr-item-title", item.title));
        copy.appendChild(el("div", "spr-item-detail", item.detail || ""));
        row.appendChild(copy);
        box.appendChild(row);
      });
      card.appendChild(box);
    });

    if (report.affirmation) card.appendChild(el("div", "spr-affirmation", report.affirmation));
    if (report.disclaimer) card.appendChild(el("p", "spr-disclaimer", report.disclaimer));

    if (inline) {
      var actions = el("div", "spr-inline-actions");
      var historyButton = el("button", "spr-btn", "查看我的往期报告");
      historyButton.type = "button";
      historyButton.addEventListener("click", openHistory);
      actions.appendChild(historyButton);
      card.appendChild(actions);
    }
    return wrap;
  }

  function removeLegacyLoadingNotes() {
    document.querySelectorAll(".submit-note").forEach(function (node) {
      var text = (node.textContent || "").trim();
      if (text.indexOf("正在读取你的简略结果") !== -1 || text.indexOf("简略结果暂时无法读取") !== -1) {
        node.remove();
      }
    });
  }

  function applyInlineReport() {
    if (!state.lastPositive) return;
    removeLegacyLoadingNotes();
    var legacy = document.querySelector(".student-report");
    var host = legacy && legacy.parentElement ? legacy.parentElement : document.querySelector(".student-report-wrap");
    if (!host) return;
    if (legacy) legacy.style.display = "none";
    var existing = host.querySelector(".spr-inline-report");
    if (existing && existing.__sprReport === state.lastPositive) return;
    var next = renderReport(state.lastPositive, true);
    next.__sprReport = state.lastPositive;
    if (existing) {
      existing.parentNode.replaceChild(next, existing);
    } else if (legacy && legacy.nextSibling) {
      host.insertBefore(next, legacy.nextSibling);
    } else {
      host.insertBefore(next, host.firstChild);
    }
  }

  function scheduleInline() {
    if (state.inlineTimer) return;
    state.inlineTimer = window.setTimeout(function () {
      state.inlineTimer = 0;
      applyInlineReport();
    }, 120);
  }

  var nativeFetch = window.fetch ? window.fetch.bind(window) : null;
  if (nativeFetch) {
    window.fetch = function () {
      var args = arguments;
      var promise = nativeFetch.apply(window, args);
      promise.then(function (response) {
        try {
          var url = "";
          if (typeof args[0] === "string") url = args[0];
          else if (args[0] && args[0].url) url = args[0].url;
          if (url.indexOf("/assessments/") !== -1 && url.indexOf("/status") !== -1) {
            response.clone().json().then(function (body) {
              var data = body && body.data ? body.data : body;
              if (data && data.positive_report) {
                state.lastPositive = data.positive_report;
                scheduleInline();
              }
            }).catch(function () {});
          }
        } catch (error) {}
      }).catch(function () {});
      return promise;
    };
  }

  var observer = new MutationObserver(function () {
    syncAuth();
    if (state.lastPositive) scheduleInline();
  });

  function boot() {
    injectStyle();
    ensureFab();
    syncAuth();
    observer.observe(document.body, { childList: true, subtree: true });
    window.setInterval(syncAuth, 1200);
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape") closeModal();
    });
    if (state.lastPositive) scheduleInline();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot, { once: true });
  } else {
    boot();
  }
})();
