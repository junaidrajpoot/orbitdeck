// The Lineup page: which names Antigravity's menu shows, and what answers each.
const MAKERS = {
  google: { name: "Gemini", company: "Google", logo: "gemini-color.svg" },
  anthropic: { name: "Claude", company: "Anthropic", logo: "claude-color.svg" },
  openai: { name: "ChatGPT", company: "OpenAI", logo: "openai.svg" },
};
const LINEUP_OFF = "off";
const LINEUP_UNSET = "None";
const DEFAULT_ENTRY = "default";
const lineup = { rows: [], providerModels: [], menuLimit: 32, picked: DEFAULT_ENTRY, request: 0 };

function menuIcon(file, company) {
  const icon = document.createElement("img");
  icon.className = "maker-icon";
  icon.src = new URL(`providers/${file}`, adminAssetBase);
  icon.alt = company;
  icon.width = 18;
  icon.height = 18;
  return icon;
}

const makerIcon = (maker) => menuIcon(MAKERS[maker].logo, MAKERS[maker].company);

function providerIcon(providerId) {
  const provider = state.config.provider_status.find((entry) => entry.provider_id === providerId);
  return menuIcon(provider?.logo_filename || "gateway.svg", providerDisplayName(providerId));
}

function lineupChoices() {
  try {
    return JSON.parse(byId("field-LINEUP")?.value || "{}") || {};
  } catch {
    return {};
  }
}

function setLineupChoice(id, target) {
  const input = byId("field-LINEUP");
  const choices = lineupChoices();
  if (target) choices[id] = target;
  else delete choices[id];
  // The server stores names in this same order, so an undone edit is no change.
  const ordered = lineup.rows.map((row) => row.id).filter((name) => choices[name]).map((name) => [name, choices[name]]);
  input.value = ordered.length ? JSON.stringify(Object.fromEntries(ordered)) : "";
  input.dispatchEvent(new Event("input", { bubbles: true }));
  renderLineup();
}

const defaultModel = () => byId("field-MODEL")?.value.trim() || "";

// What would answer after saving, worked out from the choices on this page.
function lineupAnswer(row) {
  const target = lineupChoices()[row.id];
  const own = target && target !== LINEUP_OFF ? target : row.genuine;
  const ref = own || defaultModel();
  const [provider, ...rest] = ref.split("/");
  const served = ref === row.served_ref;
  return {
    ref,
    byDefault: !own,
    model: served ? row.served_model : rest.join("/").replace(/^models\//, ""),
    provider: served ? row.served_provider : providerDisplayName(provider),
  };
}

async function refreshLineup() {
  const request = ++lineup.request;
  try {
    const { names, provider_models: providerModels, menu_limit: menuLimit } = await api("/admin/api/lineup");
    if (request !== lineup.request) return;
    lineup.rows = names;
    lineup.providerModels = providerModels;
    lineup.menuLimit = menuLimit;
    renderLineup();
  } catch (error) {
    byId("lineupGroups").textContent = `Could not load the lineup: ${error.message}`;
  }
}

function lineupVisible(row) {
  return lineupChoices()[row.id] !== LINEUP_OFF;
}

function renderLineup() {
  if (!state.config || !lineup.rows.length) return;
  const focused = document.activeElement?.id;
  const locked = !!byId("field-LINEUP")?.disabled;
  byId("lineupGroups").replaceChildren(...Object.entries(MAKERS).map(([maker, { name }]) => {
    const group = document.createElement("section");
    group.className = "lineup-group";
    const heading = document.createElement("h4");
    heading.textContent = name;
    const list = document.createElement("ul");
    list.append(...lineup.rows.filter((row) => row.maker === maker).map((row) => lineupRow(row, locked)));
    group.append(heading, list);
    return group;
  }));
  if (focused) byId(focused)?.focus({ preventScroll: true });
  renderPicker();
}

function lineupRow(row, locked) {
  const visible = lineupVisible(row);
  const target = lineupChoices()[row.id];
  const answer = lineupAnswer(row);
  const item = document.createElement("li");
  item.className = `lineup-row${visible ? "" : " off"}`;
  item.dataset.lineupName = row.id;

  const show = document.createElement("input");
  show.type = "checkbox";
  show.className = "switch";
  show.id = `lineup-show-${row.id}`;
  show.checked = visible;
  show.disabled = locked;
  show.setAttribute("aria-label", `Show ${row.label} in Antigravity`);
  show.addEventListener("change", () => setLineupChoice(row.id, show.checked ? null : LINEUP_OFF));

  const text = document.createElement("div");
  text.className = "lineup-text";
  const title = document.createElement("strong");
  title.textContent = row.label;
  const served = document.createElement("span");
  served.className = "lineup-served";
  served.textContent = !visible ? "Hidden from Antigravity's menu"
    : `Answered by ${answer.byDefault ? "Default: " : ""}${answer.model} on ${answer.provider}`;
  if (visible) served.title = answer.ref;
  text.append(title, served);

  const saved = target && target !== LINEUP_OFF ? target : "";
  const input = window.ArFormControls.configure(document.createElement("input"));
  input.type = "text";
  input.id = `lineup-model-${row.id}`;
  input.value = saved;
  input.placeholder = row.genuine ? "Google's own model" : "Uses Default";
  input.disabled = locked || !visible;
  input.setAttribute("aria-label", `Model behind ${row.label}`);
  const choose = (chosen) => {
    const value = chosen === LINEUP_UNSET ? "" : chosen.trim();
    if (value === saved) input.value = saved;
    else if (!value || /^[^/\s]+\/\S+$/.test(value)) setLineupChoice(row.id, value);
  };
  state.modelComboboxes.forEach((combobox) => {
    if (combobox.lineupName === row.id) state.modelComboboxes.delete(combobox);
  });
  const combobox = new window.ArModelCombobox(input, {
    listboxId: `lineup-options-${row.id}`,
    label: row.label,
    displayValue: (value) => value === LINEUP_UNSET ? input.placeholder : state.modelLabels.get(value) || value,
    values: () => [LINEUP_UNSET, ...state.modelOptions],
    emptyMessage: () => "No matching models. You can still type provider/model.",
    registry: state.modelComboboxes,
    browse: true,
    onSelect: choose,
  });
  combobox.lineupName = row.id;
  input.addEventListener("change", () => choose(input.value));
  const field = document.createElement("div");
  field.className = "field lineup-model";
  field.append(combobox.element);
  item.append(show, makerIcon(row.maker), text, field);
  return item;
}

function providerModelsShown() {
  const field = byId("field-ANTIGRAVITY_ALL_MODELS");
  return !field || field.checked;
}

// Antigravity drops everything past its limit, so the best of each provider go in.
function fittingProviderModels() {
  if (!providerModelsShown()) return [];
  const room = lineup.menuLimit - 1 - lineup.rows.filter(lineupVisible).length;
  return lineup.providerModels.filter((model) => model.turn < room);
}

function providerModelsNote() {
  const count = lineup.providerModels.length;
  if (!count) return "Models from your providers appear here once you add a key.";
  const offer = `Your providers offer ${count} chat model${count === 1 ? "" : "s"}.`;
  if (!providerModelsShown()) return `${offer} They are left out of the menu.`;
  const fitting = fittingProviderModels().length;
  if (fitting === count) return `${offer} They are listed after the names.`;
  return `${offer} Antigravity shows ${lineup.menuLimit} entries at most, so the best ${fitting} are listed, shared between your providers. Hide names you do not use to make room for more, or pick any model behind a name.`;
}

// The menu in Antigravity's order: Default, the names, then provider models.
function menuEntries() {
  const entries = [{ id: DEFAULT_ENTRY, label: "Default", icon: () => menuIcon("../app-icon.svg", "OrbitDeck") }];
  for (const row of lineup.rows.filter(lineupVisible)) {
    entries.push({ id: row.id, label: row.label, icon: () => makerIcon(row.maker) });
  }
  for (const model of fittingProviderModels()) {
    entries.push({ id: model.ref, label: model.label, icon: () => providerIcon(model.provider), fromProvider: true });
  }
  return entries;
}

// A working copy of Antigravity's own model menu, filled with these names.
function renderPicker() {
  const entries = menuEntries();
  if (!entries.some((entry) => entry.id === lineup.picked)) lineup.picked = DEFAULT_ENTRY;
  const list = byId("pickerList");
  const scrolled = list.scrollTop;
  list.replaceChildren(...entries.map((entry) => {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "picker-row";
    button.dataset.pickerName = entry.id;
    button.title = entry.label;
    if (entry.id === lineup.picked) button.setAttribute("aria-current", "true");
    const name = document.createElement("span");
    name.textContent = entry.label;
    button.append(entry.icon(), name);
    button.addEventListener("click", () => pickEntry(entry.id));
    item.append(button);
    return item;
  }));
  list.scrollTop = scrolled;
  const current = entries.find((entry) => entry.id === lineup.picked);
  const label = document.createElement("span");
  label.textContent = current.label;
  byId("pickerCurrent").replaceChildren(current.icon(), label);
  byId("providerModelsNote").textContent = providerModelsNote();
}

function pickEntry(id) {
  lineup.picked = id;
  renderPicker();
  const target = id === DEFAULT_ENTRY ? byId("lineupDefault") : document.querySelector(`[data-lineup-name="${CSS.escape(id)}"]`);
  target?.scrollIntoView({ block: "center", behavior: "smooth" });
  document.querySelectorAll(".targeted").forEach((other) => other.classList.remove("targeted"));
  target?.classList.add("targeted");
  byId("pickerList").querySelector(`[data-picker-name="${CSS.escape(id)}"]`)?.focus({ preventScroll: true });
}

function setupLineup() {
  byId("lineupDefault").addEventListener("change", renderLineup);
  byId("lineupMenuOptions").addEventListener("change", renderPicker);
  byId("pickerRefresh").addEventListener("click", () => void refreshLineup());
  byId("lineupAll").addEventListener("click", () => setAllNames(true));
  byId("lineupNone").addEventListener("click", () => setAllNames(false));
}

function setAllNames(visible) {
  const choices = lineupChoices();
  lineup.rows.forEach((row) => {
    if (visible === (choices[row.id] !== LINEUP_OFF)) return;
    setLineupChoice(row.id, visible ? null : LINEUP_OFF);
  });
}
