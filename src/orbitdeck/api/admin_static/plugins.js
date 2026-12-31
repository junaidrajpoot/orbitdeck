// The Plugins page. Plugin text comes from other people, so it is only
// ever shown as plain text.
window.OdPlugins = (() => {
  const base = "/admin/api/plugins";
  const el = (id) => document.getElementById(id);
  const TRUST = "It can run code on this computer with your access. Install it only if you trust who made it.";
  const RESTART = "Start a new conversation in Antigravity to use it. If it does not appear, quit and reopen Antigravity.";
  const TOOL_STATUS = {
    connected: ["Connected", "ok"],
    failed: ["Not connected", "error"],
    sign_in: ["Needs sign-in", "warn"],
  };
  let overview = null;
  let overviewRequest = 0;
  let searchRequest = 0;
  let searchTimer = null;
  let action = null;
  let busy = false;
  const toolStatus = new Map();

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text) element.textContent = text;
    return element;
  }

  function button(label, className, onClick, accessibleName = label) {
    const element = node("button", className, label);
    element.type = "button";
    element.setAttribute("aria-label", accessibleName);
    element.addEventListener("click", onClick);
    return element;
  }

  function chip(label, kind = "") {
    return node("span", `plugin-chip ${kind}`.trim(), label);
  }

  function externalLink(href, label) {
    const link = node("a", "", label);
    link.href = href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    return link;
  }

  function message(id, text, kind = "") {
    const element = el(id);
    element.textContent = text;
    element.className = `message-area ${kind}`.trim();
    element.hidden = !text;
  }

  function post(path, id) {
    return api(`${base}/${path}`, { method: "POST", body: JSON.stringify(id === undefined ? {} : { id }) });
  }

  function statusChip(name) {
    const status = TOOL_STATUS[toolStatus.get(name)];
    return status ? chip(...status) : null;
  }

  // Simple line drawings of our own; the apps' logos belong to their makers.
  const APP_ICONS = {
    blender: "M12 3 20 7.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9",
    "roblox-studio": "M7 3.5 20.5 7 17 20.5 3.5 17zM10.3 9.7l4 1-1 4-4-1z",
    playwright: "M3 5h18v14H3zM3 9h18M6 7h.01M9 7h.01M10 12l5 2-2.2 1-1 2.2z",
    context7: "M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3zM5 17a3 3 0 0 1 3-3h11M9 8h6",
  };

  function appIcon(id) {
    const holder = node("span", "app-icon");
    holder.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path/></svg>';
    holder.querySelector("path").setAttribute("d", APP_ICONS[id] || "M5 5h14v14H5z");
    return holder;
  }

  function renderApps() {
    el("pluginApps").replaceChildren(...overview.apps.map((app) => {
      const card = node("article", "app-card");
      card.dataset.app = app.id;
      const title = node("div", "plugin-title");
      title.append(node("strong", "", app.title));
      if (app.installed) title.append(statusChip(app.tool) || chip("Added", "ok"));
      const maker = node("p", "plugin-source", "By ");
      maker.append(externalLink(app.homepage, app.publisher));
      card.append(appIcon(app.id), title, node("p", "plugin-text", app.description), maker);
      if (app.problem && !app.installed) card.append(node("p", "plugin-problem", app.problem));
      if (app.installed) {
        card.append(button("How to use", "secondary-button", () => showSteps(app), `How to use ${app.title}`));
      } else {
        const connect = button("Install", "primary-button", () => confirmApp(app), `Install ${app.title}`);
        connect.disabled = Boolean(app.problem);
        card.append(connect);
      }
      return card;
    }));
  }

  function installedRow(name, chips, buttons) {
    const row = node("li", "plugin-row");
    row.dataset.installed = name;
    const text = node("div", "plugin-row-text");
    const title = node("div", "plugin-title");
    title.append(node("strong", "", name), ...chips.filter(Boolean));
    text.append(title);
    const actions = node("div", "plugin-row-actions");
    actions.append(...buttons);
    row.append(text, actions);
    return row;
  }

  function toggleButton(name, enabled, path, id) {
    return button(enabled ? "Turn off" : "Turn on", "secondary-button", (event) => {
      void change(event.currentTarget, () => post(`${path}${enabled ? "disable" : "enable"}`, id));
    }, `Turn ${enabled ? "off" : "on"} ${name}`);
  }

  function count(value, noun) {
    return value ? chip(`${value} ${noun}${value === 1 ? "" : "s"}`) : null;
  }

  function renderInstalled() {
    const rows = overview.plugins.map((plugin) => installedRow(plugin.id, [
      plugin.enabled ? chip("On", "ok") : chip("Off"),
      count(plugin.skills, "skill"),
      count(plugin.tools, "tool"),
    ], [
      toggleButton(plugin.id, plugin.enabled, "", plugin.id),
      button("Remove", "secondary-button", () => confirmRemove(plugin.id, () => post("uninstall", plugin.id)), `Remove ${plugin.id}`),
    ]));
    rows.push(...overview.tools.map((tool) => installedRow(tool.name, [
      tool.enabled ? chip("On", "ok") : chip("Off"),
      chip(tool.kind === "website" ? "Online tool" : "Tool"),
      statusChip(tool.name),
    ], [
      button("Check", "secondary-button", (event) => {
        void change(event.currentTarget, async () => {
          toolStatus.set(tool.name, (await post("tools/check", tool.name)).status);
        }, "Checking…");
      }, `Check ${tool.name}`),
      toggleButton(tool.name, tool.enabled, "tools/", tool.name),
      button("Remove", "secondary-button", () => confirmRemove(tool.name, async () => {
        await post("tools/remove", tool.name);
        toolStatus.delete(tool.name);
      }), `Remove ${tool.name}`),
    ])));
    el("pluginInstalled").replaceChildren(...rows);
    el("pluginInstalledEmpty").hidden = rows.length > 0;
  }

  function renderNotice() {
    el("pluginSetup").hidden = overview.agy;
    el("agyCommand").textContent = overview.agy_install;
    el("pluginFind").hidden = !overview.agy;
    el("importClaude").hidden = !overview.agy;
    if (overview.agy && !overview.git) {
      message("pluginNotice", "Plugins need Git. Install it from git-scm.com and restart OrbitDeck. The apps below work without it.", "warn");
    } else {
      message("pluginNotice", overview.plugins_problem, "error");
    }
  }

  async function refresh() {
    const request = ++overviewRequest;
    if (!overview) message("pluginNotice", "Loading…");
    el("retryPlugins").hidden = true;
    try {
      const result = await api(base);
      if (request !== overviewRequest) return;
      overview = result;
      renderNotice();
      renderApps();
      renderInstalled();
    } catch (error) {
      if (request !== overviewRequest) return;
      message("pluginNotice", error.message, "error");
      el("retryPlugins").hidden = false;
    }
  }

  async function search() {
    clearTimeout(searchTimer);
    if (!overview?.agy) return;
    const request = ++searchRequest;
    const query = el("pluginSearch").value.trim();
    el("pluginSearchCount").textContent = "Searching…";
    try {
      const result = await api(`${base}/search?q=${encodeURIComponent(query)}`);
      if (request !== searchRequest) return;
      message("pluginSearchMessage", "");
      const total = result.total.toLocaleString();
      el("pluginSearchCount").textContent = result.total > result.results.length
        ? `First ${result.results.length} of ${total}`
        : `${total} ${result.total === 1 ? "plugin" : "plugins"}`;
      renderResults(result.results);
    } catch (error) {
      if (request !== searchRequest) return;
      el("pluginSearchCount").textContent = "";
      message("pluginSearchMessage", error.message, "error");
    }
  }

  function renderResults(results) {
    const installed = new Set(overview.plugins.map((plugin) => plugin.id));
    el("pluginResults").replaceChildren(...results.map((plugin) => {
      const row = node("li", "plugin-row");
      row.dataset.plugin = plugin.name;
      const text = node("div", "plugin-row-text");
      const title = node("div", "plugin-title");
      title.append(node("strong", "", plugin.name));
      if (plugin.category) title.append(chip(plugin.category));
      const source = node("p", "plugin-source");
      source.append(externalLink(plugin.target, `github.com/${plugin.repository}`));
      text.append(title, node("p", "plugin-text", plugin.description || "No description."), source);
      const actions = node("div", "plugin-row-actions");
      if (installed.has(plugin.name)) {
        actions.append(chip("Installed", "ok"));
      } else {
        const install = button("Install", "primary-button", () => confirmPlugin(plugin), `Install ${plugin.name}`);
        install.disabled = !overview.git;
        actions.append(install);
      }
      row.append(text, actions);
      return row;
    }));
  }

  // Row buttons: one change at a time, then show the real state again.
  async function change(control, operation, label = "Working…") {
    if (busy) return;
    busy = true;
    const text = control.textContent;
    control.disabled = true;
    control.textContent = label;
    try {
      await operation();
      await refresh();
    } catch (error) {
      message("pluginNotice", error.message, "error");
      control.disabled = false;
      control.textContent = text;
    } finally {
      busy = false;
    }
  }

  function openDialog({ title, text, steps = [], source = null, confirm = null, working = "", run = null }) {
    if (busy) return;
    action = run ? { run, working } : null;
    el("pluginDialogTitle").textContent = title;
    el("pluginDialogText").textContent = text;
    el("pluginDialogSteps").replaceChildren(...steps.map((step) => node("li", "", step)));
    el("pluginDialogSteps").hidden = !steps.length;
    el("pluginDialogSource").replaceChildren(...(source ? [document.createTextNode("Source: "), source] : []));
    el("pluginDialogSource").hidden = !source;
    message("pluginDialogMessage", "");
    const confirmButton = el("confirmPluginDialog");
    confirmButton.hidden = !confirm;
    confirmButton.disabled = false;
    confirmButton.textContent = confirm || "";
    el("cancelPluginDialog").textContent = confirm ? "Cancel" : "Close";
    if (!el("pluginDialog").open) el("pluginDialog").showModal();
  }

  async function runDialog() {
    if (busy || !action) return;
    const { run, working } = action;
    busy = true;
    el("confirmPluginDialog").disabled = true;
    message("pluginDialogMessage", working);
    let done;
    try {
      done = await run();
    } catch (error) {
      message("pluginDialogMessage", error.message, "error");
      el("confirmPluginDialog").disabled = false;
      return;
    } finally {
      busy = false;
    }
    await refresh();
    void search();
    if (done) {
      openDialog(done);
      message("pluginDialogMessage", done.message, done.kind);
    } else {
      el("pluginDialog").close();
    }
  }

  function installedMessage(status) {
    const total = Number(status.split(":")[1] || 1);
    return total === 1 ? "Installed." : `Installed ${total} plugins.`;
  }

  function confirmInstall(name, target, operation) {
    openDialog({
      title: `Install ${name}?`,
      text: TRUST,
      source: externalLink(target, target.replace("https://", "")),
      confirm: "Install",
      working: "Installing… This can take a minute.",
      run: async () => ({
        title: name,
        text: RESTART,
        message: installedMessage((await operation()).status),
        kind: "ok",
      }),
    });
  }

  function confirmPlugin(plugin) {
    confirmInstall(plugin.name, plugin.target, () => post("install", plugin.name));
  }

  function addFromGithub() {
    const text = el("pluginAddress").value.trim();
    const path = text.replace(/^https:\/\/(www\.)?github\.com\//i, "").replace(/\/+$/, "");
    if (!/^[\w-]+\/[\w.-]+(\/tree\/.+)?$/.test(path)) {
      message("pluginAddressMessage", "Enter a GitHub address such as https://github.com/owner/repository.", "error");
      return;
    }
    message("pluginAddressMessage", "");
    confirmInstall(path.split("/").pop(), `https://github.com/${path}`, async () => {
      const result = await post("add", `https://github.com/${path}`);
      el("pluginAddress").value = "";
      return result;
    });
  }

  function confirmImport() {
    openDialog({
      title: "Copy plugins from Claude Code?",
      text: "Antigravity gets a copy of every plugin you installed in Claude Code. They can run code on this computer with your access, just as they do there.",
      confirm: "Copy",
      working: "Copying…",
      run: async () => {
        const total = Number((await post("import")).status.split(":")[1]);
        return {
          title: "Plugins from Claude Code",
          text: total ? RESTART : "",
          message: total ? `Copied ${total} plugin${total === 1 ? "" : "s"}.` : "No Claude Code plugins were found on this computer.",
          kind: total ? "ok" : "warn",
        };
      },
    });
  }

  function confirmApp(app) {
    openDialog({
      title: `Install ${app.title}?`,
      text: `${app.description} ${TRUST}`,
      steps: app.steps,
      source: externalLink(app.homepage, app.homepage.replace("https://", "")),
      confirm: "Install",
      working: "Installing… The first time can take a few minutes.",
      run: async () => {
        const { status } = await post("apps/connect", app.id);
        toolStatus.set(app.tool, status);
        const connected = status === "connected";
        return {
          title: app.title,
          text: RESTART,
          steps: app.steps,
          message: connected ? "Installed and answering." : "Added, but it did not answer yet. Follow these steps, then click Check in the Installed list.",
          kind: connected ? "ok" : "warn",
        };
      },
    });
  }

  function showSteps(app) {
    openDialog({
      title: `Use ${app.title}`,
      text: "Start a new conversation in Antigravity and name the app in your request.",
      steps: app.steps,
      source: externalLink(app.homepage, app.homepage.replace("https://", "")),
    });
  }

  function confirmRemove(name, run) {
    openDialog({
      title: `Remove ${name}?`,
      text: "Antigravity will not be able to use it any more. Its saved settings, including any keys, are removed too.",
      confirm: "Remove",
      working: "Removing…",
      run: async () => { await run(); },
    });
  }

  const dialog = el("pluginDialog");
  const close = () => { if (!busy) dialog.close(); };
  el("closePluginDialog").addEventListener("click", close);
  el("cancelPluginDialog").addEventListener("click", close);
  dialog.addEventListener("cancel", (event) => { if (busy) event.preventDefault(); });
  el("confirmPluginDialog").addEventListener("click", runDialog);
  el("retryPlugins").addEventListener("click", () => window.OdPlugins.open());
  el("importClaude").addEventListener("click", confirmImport);
  window.ArFormControls.configure(el("pluginAddress"));
  el("addPlugin").addEventListener("click", addFromGithub);
  el("pluginAddress").addEventListener("keydown", (event) => { if (event.key === "Enter") addFromGithub(); });
  window.ArFormControls.configure(el("pluginSearch"));
  el("pluginSearch").addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(search, 250);
  });

  return {
    async open() {
      await refresh();
      await search();
    },
  };
})();
