// Shows which of the saved providers answer right now.

const PROVIDER_VERDICTS = [
  { key: "ok", label: "Working" },
  { key: "busy", label: "Slow" },
  { key: "refused", label: "Busy" },
  { key: "broken", label: "Not working" },
];

// The best result counts: one broken model does not make a provider broken.
function providerVerdict(provider) {
  const index = PROVIDER_VERDICTS.findIndex(({ key }) => provider.models.some((model) => model.status === key));
  return index < 0 ? { key: "", label: "Not tested", rank: PROVIDER_VERDICTS.length } : { ...PROVIDER_VERDICTS[index], rank: index };
}

function providerTestRow(provider, verdict) {
  const row = document.createElement("tr");
  const name = document.createElement("th");
  name.scope = "row";
  name.textContent = providerDisplayName(provider.provider);
  const result = document.createElement("td");
  const chip = document.createElement("span");
  chip.className = `auto-set-chip ${verdict.key}`;
  chip.textContent = verdict.label;
  result.append(chip);
  const models = document.createElement("td");
  if (provider.models.length) {
    const list = document.createElement("ul");
    list.className = "provider-test-models";
    list.append(...provider.models.map((model) => {
      const item = document.createElement("li");
      const code = document.createElement("code");
      code.textContent = model.ref.slice(model.ref.indexOf("/") + 1);
      item.append(code, `: ${model.reason}`);
      return item;
    }));
    models.append(list);
  } else {
    models.textContent = "Every chat model it lists costs money.";
  }
  row.append(name, result, models);
  return row;
}

function renderProviderTest(providers) {
  const rated = providers.map((provider) => ({ provider, verdict: providerVerdict(provider) }));
  rated.sort((a, b) => a.verdict.rank - b.verdict.rank);
  const table = document.createElement("table");
  table.className = "auto-set-table";
  const head = document.createElement("tr");
  head.append(...["Provider", "Result", "Models tested"].map((text) => {
    const cell = document.createElement("th");
    cell.textContent = text;
    return cell;
  }));
  table.append(head, ...rated.map(({ provider, verdict }) => providerTestRow(provider, verdict)));
  byId("providerTestResults").replaceChildren(table);
  const working = rated.filter(({ verdict }) => verdict.key === "ok").length;
  return `${working} of ${providers.length} provider${providers.length === 1 ? "" : "s"} answered quickly just now.`;
}

async function runProviderTest() {
  const button = byId("runProviderTest");
  const status = byId("providerTestStatus");
  if (button.disabled) return;
  button.disabled = true;
  byId("providerTestResults").replaceChildren();
  status.className = "message-area";
  status.textContent = "Testing your providers. This can take up to a minute…";
  try {
    const { providers } = await api("/admin/api/providers/probe", { method: "POST", body: "{}" });
    status.textContent = providers.length ? renderProviderTest(providers) : "No models found. Add a key first, then try again.";
    status.className = `message-area ${providers.length ? "ok" : "error"}`;
  } catch (error) {
    status.textContent = `Could not test your providers: ${error.message}`;
    status.className = "message-area error";
  } finally {
    button.disabled = false;
  }
}

function setupProviderTest() {
  const dialog = byId("providerTestDialog");
  byId("openProviderTest").addEventListener("click", () => {
    dialog.showModal();
    runProviderTest();
  });
  byId("runProviderTest").addEventListener("click", runProviderTest);
  byId("closeProviderTest").addEventListener("click", () => dialog.close());
}
