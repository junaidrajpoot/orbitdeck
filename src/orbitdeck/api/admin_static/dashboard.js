// The Dashboard's token meter: use this month against the saved keys' free tiers.
const usage = { data: null, request: 0 };
const USAGE_BASIS = {
  published: "Published limit",
  estimated: "Estimated from requests",
  speed_only: "Speed limit only",
  unpublished: "No total published",
};

function compactTokens(value) {
  for (const [size, unit] of [[1e9, "B"], [1e6, "M"], [1e3, "K"]]) {
    if (value < size * 0.9995) continue;
    const scaled = value / size;
    return `${scaled >= 100 ? Math.round(scaled) : Number(scaled.toFixed(1))}${unit}`;
  }
  return String(value);
}

async function refreshUsage() {
  const request = ++usage.request;
  try {
    const data = await api("/admin/api/usage");
    if (request !== usage.request) return;
    usage.data = data;
    renderUsage();
  } catch (error) {
    if (request === usage.request) byId("meterNote").textContent = `Could not load token use: ${error.message}`;
  }
}

function renderUsage() {
  const { data } = usage;
  if (!data) return;
  const month = new Date(`${data.month}-01T00:00:00Z`).toLocaleDateString(undefined, { month: "long", year: "numeric", timeZone: "UTC" });
  byId("meterTitle").textContent = `${data.allowance ? "Free tokens" : "Tokens"} used in ${month}`;
  // The figure and the bar describe the same thing: use of the counted allowance.
  byId("meterUsed").textContent = compactTokens(data.allowance ? data.used_of_allowance : data.used);
  byId("meterOf").textContent = data.allowance ? `of ${compactTokens(data.allowance)} from your keys`
    : data.used ? "none of your keys has a countable free limit" : "add a key to start your free allowance";
  const share = data.allowance ? data.used_of_allowance / data.allowance : 0;
  const meter = byId("meterBar");
  meter.setAttribute("aria-valuenow", String(Math.min(100, Math.round(share * 100))));
  meter.setAttribute("aria-valuetext", data.allowance
    ? `${compactTokens(data.used_of_allowance)} of ${compactTokens(data.allowance)} tokens` : "No free allowance yet");
  meter.dataset.level = share >= 0.9 ? "high" : share >= 0.75 ? "warn" : "ok";
  // A small use still shows as a sliver, so the bar never looks broken.
  meter.firstElementChild.style.width = share ? `${Math.min(100, Math.max(0.8, share * 100))}%` : "0";

  const keys = data.providers.filter((row) => row.ready);
  const uncounted = keys.filter((row) => !row.allowance);
  byId("meterHint").textContent = [
    keys.length && !data.used ? "Adding a key raises your total. The used number goes up after each answer through OrbitDeck." : "",
    uncounted.length ? `Not in the total, because no monthly limit is published: ${uncounted.map((row) => row.name).join(", ")}.` : "",
  ].filter(Boolean).join(" ");

  const left = Math.max(0, data.allowance - data.used_of_allowance);
  const facts = [
    ["Left this month", compactTokens(left)],
    ["All tokens, any provider", compactTokens(data.used)],
    ["Your keys at full speed", compactTokens(data.allowance + data.nonstop)],
  ];
  byId("meterFacts").replaceChildren(...facts.map(([label, value]) => {
    const item = document.createElement("div");
    const term = document.createElement("dt");
    term.textContent = label;
    const detail = document.createElement("dd");
    detail.textContent = value;
    item.append(term, detail);
    return item;
  }));
  byId("meterNote").textContent =
    `Counts only free tiers with a stated token or request limit, checked ${data.checked_on}. ` +
    `Request limits count as ${data.tokens_per_request.toLocaleString()} tokens each.`;
  renderPool(data);
  renderDays(data.days);
  renderUsageTable(data.providers);
}

const POOL_COLORS = 7;

// Every provider's free tier as one bar: stated limits plus speed limits run nonstop.
function renderPool(data) {
  const sized = data.providers
    .map((row) => ({ name: row.name, ready: row.ready, tokens: (row.allowance || 0) + (row.nonstop || 0) }))
    .filter((row) => row.tokens).sort((first, second) => second.tokens - first.tokens);
  const rest = sized.slice(POOL_COLORS);
  const parts = sized.slice(0, POOL_COLORS);
  if (rest.length) {
    parts.push({
      name: `${rest.length} more`,
      detail: rest.map((row) => `${row.name} ${compactTokens(row.tokens)}`).join(", "),
      ready: false,
      tokens: rest.reduce((sum, row) => sum + row.tokens, 0),
    });
  }
  byId("poolTotal").textContent = `Up to ${compactTokens(data.allowance_all + data.nonstop_all)}`;
  byId("poolProviders").textContent = `from ${sized.length} providers`;
  byId("poolBar").replaceChildren(...parts.map((part) => {
    const segment = document.createElement("span");
    segment.style.flexGrow = String(part.tokens);
    segment.title = `${part.name}: ${compactTokens(part.tokens)}`;
    return segment;
  }));
  byId("poolLegend").replaceChildren(...parts.map((part) => {
    const item = document.createElement("li");
    if (part.detail) item.title = part.detail;
    const name = document.createElement("span");
    name.textContent = part.name;
    if (part.ready) {
      const added = document.createElement("small");
      added.textContent = "Key added";
      name.append(" ", added);
    }
    const value = document.createElement("strong");
    value.textContent = compactTokens(part.tokens);
    item.append(name, value);
    return item;
  }));
  byId("poolNote").textContent =
    `${compactTokens(data.allowance_all)} of this is a stated daily or monthly limit. ` +
    `The other ${compactTokens(data.nonstop_all)} assumes services that set only a speed limit run day and night, ` +
    `at ${data.tokens_per_request.toLocaleString()} tokens a request. Normal work uses far less.`;
}

function dayLabel(date) {
  return new Date(`${date}T00:00:00Z`).toLocaleDateString(undefined, { month: "short", day: "numeric", timeZone: "UTC" });
}

function niceCeiling(value) {
  if (value <= 0) return 0;
  const power = 10 ** Math.floor(Math.log10(value));
  return [1, 2, 2.5, 5, 10].find((step) => step * power >= value) * power;
}

function renderDays(days) {
  const top = niceCeiling(Math.max(...days.map((day) => day.tokens)));
  const chart = byId("dayChart");
  byId("dayEmpty").hidden = top > 0;
  chart.hidden = !top;
  if (!top) return;
  const axis = document.createElement("div");
  axis.className = "day-axis";
  axis.setAttribute("aria-hidden", "true");
  axis.append(...[top, top / 2, 0].map((value) => {
    const tick = document.createElement("span");
    tick.textContent = compactTokens(value);
    return tick;
  }));
  const plot = document.createElement("div");
  plot.className = "day-plot";
  const tip = document.createElement("div");
  tip.className = "day-tip";
  tip.hidden = true;
  const show = (column, day) => {
    const value = document.createElement("strong");
    value.textContent = `${day.tokens.toLocaleString()} tokens`;
    tip.replaceChildren(value, dayLabel(day.date));
    tip.hidden = false;
    const half = tip.offsetWidth / 2;
    const middle = column.offsetLeft + column.offsetWidth / 2;
    tip.style.left = `${Math.max(half, Math.min(plot.clientWidth - half, middle))}px`;
  };
  plot.append(...days.map((day) => {
    const column = document.createElement("div");
    column.className = "day-column";
    column.tabIndex = -1;
    const bar = document.createElement("span");
    bar.style.height = day.tokens ? `max(2px, ${(day.tokens / top) * 100}%)` : "0";
    column.append(bar);
    column.addEventListener("pointerenter", () => show(column, day));
    return column;
  }), tip);
  plot.addEventListener("pointerleave", () => { tip.hidden = true; });
  const dates = document.createElement("div");
  dates.className = "day-dates";
  dates.setAttribute("aria-hidden", "true");
  dates.append(...[days[0], days[Math.floor(days.length / 2)], days.at(-1)].map((day) => {
    const label = document.createElement("span");
    label.textContent = dayLabel(day.date);
    return label;
  }));
  chart.replaceChildren(axis, plot, dates);
  byId("dayTable").replaceChildren(...days.filter((day) => day.tokens).map((day) => {
    const row = document.createElement("tr");
    const name = document.createElement("th");
    name.scope = "row";
    name.textContent = dayLabel(day.date);
    const value = document.createElement("td");
    value.textContent = day.tokens.toLocaleString();
    row.append(name, value);
    return row;
  }));
}

function renderUsageTable(providers) {
  const order = (first, second) => (second.used - first.used) || ((second.allowance || 0) - (first.allowance || 0)) ||
    ((second.nonstop || 0) - (first.nonstop || 0));
  const mine = providers.filter((row) => row.ready || row.used).sort(order);
  const others = providers.filter((row) => !row.ready && !row.used).sort(order);
  byId("usageMine").replaceChildren(...mine.map((row) => usageRow(row)));
  byId("usageMineEmpty").hidden = mine.length > 0;
  byId("usageOthers").replaceChildren(...others.filter((row) => row.allowance).map((row) => usageRow(row, true)));
  const uncounted = others.filter((row) => !row.allowance);
  byId("usageUncounted").replaceChildren(...uncounted.map((row) => usageRow(row, true)));
  byId("usageUncountedMore").hidden = !uncounted.length;
  byId("usageUncountedMore").querySelector("summary").textContent = `${uncounted.length} more free providers without a stated total`;
  byId("usageOthersPanel").hidden = !others.length;
}

function usageRow(row, canAdd = false) {
  const item = document.createElement("li");
  item.className = "usage-row";
  item.dataset.usageProvider = row.id;
  const provider = state.config?.provider_status.find((entry) => entry.provider_id === row.id);
  const logo = document.createElement("img");
  logo.className = "provider-logo";
  logo.alt = "";
  if (provider?.logo_filename) logo.src = new URL(`providers/${provider.logo_filename}`, adminAssetBase);
  else logo.src = new URL("providers/gateway.svg", adminAssetBase);
  const text = document.createElement("div");
  const name = document.createElement("strong");
  name.textContent = row.name;
  const limit = document.createElement("span");
  limit.textContent = row.limit || "Your own endpoint or a paid plan";
  if (row.basis) limit.title = USAGE_BASIS[row.basis];
  text.append(name, limit);
  const amount = document.createElement("div");
  amount.className = "usage-amount";
  const value = document.createElement("strong");
  const per = document.createElement("span");
  if (canAdd) {
    value.textContent = row.allowance ? `+${compactTokens(row.allowance)}` : "Not counted";
    per.textContent = row.allowance ? (row.basis === "estimated" ? "a month, estimated" : "a month") : USAGE_BASIS[row.basis] || "";
  } else {
    value.textContent = compactTokens(row.used);
    per.textContent = row.allowance ? `of ${compactTokens(row.allowance)}` : "total not published";
  }
  amount.append(value, per);
  item.append(logo, text, amount);
  if (canAdd && provider) {
    const add = authButton("Add key", () => {
      navigateToView("keys");
      void openProviderDialog(row.id);
    }, "secondary-button");
    add.setAttribute("aria-label", `Add key: ${row.name}`);
    item.append(add);
  }
  return item;
}

// An open Dashboard follows the answers as they come in.
function followUsage() {
  const view = document.querySelector('.admin-view[data-view="home"]');
  if (usage.data && !document.hidden && view.classList.contains("active")) void refreshUsage();
}
setInterval(followUsage, 15_000);
document.addEventListener("visibilitychange", followUsage);
