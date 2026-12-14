const STORE_KEY = "7kr-gear-optimizer-v1";
const SUB_PLACES = ["l1", "r1", "l2", "r2"];
const state = {
  gear: [],
  sets: GearCatalog.defaultSets(),
  editing: null,
  loadouts: [],
  picked: 0,
};

const $ = (id) => document.getElementById(id);

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}

function newId() {
  if (globalThis.crypto && crypto.randomUUID) return crypto.randomUUID().replace(/-/g, "");
  return `${Date.now().toString(16)}${Math.random().toString(16).slice(2)}`;
}

function statName(id) {
  return GearCatalog.STATS[id]?.name || id || "Unknown stat";
}

function setName(id) {
  return state.sets[id]?.name || id || "Unknown set";
}

function unitOf(id) {
  return GearCatalog.STATS[id]?.unit || "";
}

function statsById(ids) {
  return ids.map((id) => (GearCatalog.STATS[id] ? { id, ...GearCatalog.STATS[id] } : null)).filter(Boolean);
}

function mainStats(slot) {
  if (slot === "weapon") return statsById(GearCatalog.WEAPON_MAIN_IDS);
  if (slot === "armor") return statsById(GearCatalog.ARMOR_MAIN_IDS);
  const ids = [...new Set([...GearCatalog.WEAPON_MAIN_IDS, ...GearCatalog.ARMOR_MAIN_IDS, ...GearCatalog.SUB_IDS])];
  return statsById(ids);
}

function subStats() {
  return statsById(GearCatalog.SUB_IDS);
}

function baseStats(slot) {
  if (slot === "weapon") return statsById(["atk_flat", "matk_flat"]);
  if (slot === "armor") return statsById(["def_flat", "hp_flat"]);
  return [];
}

function optionHtml(stats, selected, blank) {
  const known = stats.some((stat) => stat.id === selected);
  const extra = selected && !known ? `<option value="${escapeHtml(selected)}" selected>${escapeHtml(statName(selected))}</option>` : "";
  const empty = blank && !extra ? `<option value="">${escapeHtml(blank)}</option>` : blank ? `<option value="">${escapeHtml(blank)}</option>` : "";
  return empty + extra + stats
    .map((stat) => `<option value="${escapeHtml(stat.id)}"${stat.id === selected ? " selected" : ""}>${escapeHtml(stat.name)}</option>`)
    .join("");
}

function loadStore() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORE_KEY) || "null");
    if (!saved || typeof saved !== "object") return;
    state.sets = GearCatalog.mergeSets(saved.sets);
    const gear = [];
    for (const piece of saved.gear || []) {
      try {
        const clean = GearRules.cleanPiece(piece);
        if (!clean.id) clean.id = newId();
        gear.push(clean);
      } catch (error) {
        /* Skip a record this page cannot read. */
      }
    }
    state.gear = gear;
  } catch (error) {
    state.gear = [];
    state.sets = GearCatalog.defaultSets();
  }
}

function saveStore() {
  localStorage.setItem(STORE_KEY, JSON.stringify({ gear: state.gear, sets: state.sets }));
}

function switchTab(name) {
  document.querySelectorAll(".gear-opt .tab").forEach((button) => {
    button.classList.toggle("is-on", button.dataset.tab === name);
  });
  for (const id of ["add", "inventory", "recommend"]) $(id).hidden = id !== name;
  if (name === "inventory") renderGear();
  if (name === "recommend") renderSets();
}

document.querySelectorAll(".gear-opt .tab").forEach((button) => {
  button.addEventListener("click", () => switchTab(button.dataset.tab));
});

function selectSlot(slot) {
  const form = $("add-form");
  form.dataset.slot = slot;
  form.querySelectorAll("[data-slot]").forEach((button) => button.classList.toggle("is-on", button.dataset.slot === slot));
  const baseRow = form.querySelector("[data-base-row]");
  const setLabel = form.querySelector("[data-set]").closest("label");
  const accessory = slot === "accessory";
  baseRow.hidden = accessory;
  setLabel.hidden = accessory;
  $("base-label").textContent = slot === "armor" ? "Innate stat on the armor" : "Attack on the weapon";
  const base = form.querySelector("[data-base-stat]");
  const previousBase = base.value;
  base.innerHTML = optionHtml(baseStats(slot), previousBase, slot === "weapon" ? "Physical or magic attack" : "Defense or HP");
  const main = form.querySelector("[data-main-stat]");
  const previousMain = main.value;
  main.innerHTML = optionHtml(mainStats(slot), previousMain, "Pick a main stat");
}

function buildSubFields(root, lines) {
  const box = root.querySelector("[data-subs]");
  box.innerHTML = SUB_PLACES.map((place, index) => {
    const line = (lines || []).find((item) => item.place === place) || {};
    return `<div class="value-line">
      <label>Sub ${index + 1} <select data-sub-stat>${optionHtml(subStats(), line.stat || "", "None")}</select></label>
      <label>Value <input data-sub-value type="number" min="0" step="0.1" value="${line.value ?? ""}" /></label>
    </div>`;
  }).join("");
}

function fillSetSelect(select, selected) {
  const options = [`<option value="">Unknown set</option>`]
    .concat(Object.entries(state.sets).map(([id, spec]) => `<option value="${escapeHtml(id)}"${id === selected ? " selected" : ""}>${escapeHtml(spec.name)}</option>`));
  select.innerHTML = options.join("");
}

function readNumber(raw, label) {
  if (String(raw).trim() === "") return null;
  const number = Number(raw);
  if (!Number.isFinite(number)) throw new Error(`Enter a number for ${label}.`);
  return number;
}

function showAddError(error) {
  const node = $("add-error");
  node.hidden = !error;
  node.textContent = error ? error.message || String(error) : "";
}

$("add-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const button = event.submitter;
  if (button) button.disabled = true;
  try {
    const draft = readPiece($("add-form"));
    draft.id = newId();
    const match = state.gear.find((piece) => GearRules.sameEquipment(draft, piece));
    if (match) {
      match.quantity = (Number(match.quantity) || 1) + draft.quantity;
      saveStore();
      $("add-message").textContent = `Already saved. You now have ${match.quantity} of that ${setName(match.set_id)} ${match.slot}.`;
    } else {
      state.gear.unshift(draft);
      saveStore();
      $("add-message").textContent = `Added ${setName(draft.set_id)} ${draft.slot}.`;
    }
    showAddError(null);
    $("add-form").querySelector("[data-base-value]").value = "";
    $("add-form").querySelector("[data-main-value]").value = "";
    $("add-form").querySelectorAll("[data-sub-value]").forEach((input) => {
      input.value = "";
    });
    $("add-form").querySelector("[data-quantity]").value = "1";
  } catch (error) {
    showAddError(error);
  } finally {
    if (button) button.disabled = false;
  }
});

$("add-form").querySelectorAll("[data-slot]").forEach((button) => {
  button.addEventListener("click", () => selectSlot(button.dataset.slot));
});

function pieceStatTotal(piece, statId) {
  return piece.lines.reduce((sum, line) => {
    if (line.kind === "base" || line.stat !== statId) return sum;
    return sum + Number(line.value || 0);
  }, 0);
}

function mainFilterIds() {
  const ids = new Set([...GearCatalog.WEAPON_MAIN_IDS, ...GearCatalog.ARMOR_MAIN_IDS]);
  for (const piece of state.gear) {
    for (const line of piece.lines) if (line.kind === "main" && line.stat) ids.add(line.stat);
  }
  return ids;
}

function minStatIds() {
  const ids = new Set([...mainFilterIds(), ...GearCatalog.SUB_IDS]);
  for (const piece of state.gear) {
    for (const line of piece.lines) if (line.kind !== "base" && line.stat) ids.add(line.stat);
  }
  return ids;
}

function statChoices(ids, selected) {
  const order = GearCatalog.statList().map((stat) => stat.id);
  return [...ids]
    .sort((left, right) => order.indexOf(left) - order.indexOf(right))
    .map((id) => `<option value="${escapeHtml(id)}"${id === selected ? " selected" : ""}>${escapeHtml(statName(id))}</option>`)
    .join("");
}

function fillGearFilters() {
  const setSelect = $("filter-set");
  const mainSelect = $("filter-main");
  const currentSet = setSelect.value;
  const currentMain = mainSelect.value;
  const setIds = new Set(Object.keys(state.sets));
  for (const piece of state.gear) if (piece.set_id) setIds.add(piece.set_id);
  const named = [...setIds].map((id) => [id, setName(id)]).sort((left, right) => left[1].localeCompare(right[1]));
  const unknown = state.gear.some((piece) => !piece.set_id) ? `<option value="__none">Unknown set</option>` : "";
  setSelect.innerHTML = `<option value="">Any set</option>${named.map(([id, name]) => `<option value="${escapeHtml(id)}">${escapeHtml(name)}</option>`).join("")}${unknown}`;
  setSelect.value = [...setSelect.options].some((option) => option.value === currentSet) ? currentSet : "";
  mainSelect.innerHTML = `<option value="">Any main stat</option>${statChoices(mainFilterIds(), currentMain)}`;
  mainSelect.value = [...mainSelect.options].some((option) => option.value === currentMain) ? currentMain : "";
}

function minRules() {
  return [...document.querySelectorAll(".min-filter")]
    .map((row) => ({ stat: row.querySelector("[data-min-stat]").value, raw: row.querySelector("[data-min-value]").value }))
    .filter((rule) => rule.stat && rule.raw !== "" && Number.isFinite(Number(rule.raw)))
    .map((rule) => ({ stat: rule.stat, minimum: Number(rule.raw) }));
}

function formatStatTotal(statId, total) {
  const rounded = Math.round(total * 10) / 10;
  const text = Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
  const unit = unitOf(statId);
  const suffix = unit === "%" ? "%" : unit === "turns" ? " turns" : "";
  return `${statName(statId)} ${text}${suffix}`;
}

function lineText(line) {
  let name = line.stat ? statName(line.stat) : "unlabeled";
  const percent = line.unit === "%";
  if (percent && name.endsWith(" %")) name = name.slice(0, -2);
  const suffix = percent ? "%" : line.unit === "turns" ? " turns" : "";
  return `${line.value}${suffix} ${name}`;
}

function formatLine(line) {
  return `${line.kind}: ${lineText(line)}`;
}

function renderGear() {
  const list = $("gear-list");
  fillGearFilters();
  const slot = $("filter-slot").value;
  const setId = $("filter-set").value;
  const main = $("filter-main").value;
  const rules = minRules();
  const rows = state.gear.filter((piece) => {
    if (slot && piece.slot !== slot) return false;
    if (setId === "__none") return !piece.set_id;
    if (setId && piece.set_id !== setId) return false;
    if (main && !piece.lines.some((line) => line.kind === "main" && line.stat === main)) return false;
    return rules.every((rule) => pieceStatTotal(piece, rule.stat) >= rule.minimum);
  });
  const equipped = rows.filter((piece) => piece.assigned_to).length;
  const total = state.gear.length;
  $("gear-count").textContent = total
    ? `${rows.length === total ? `${rows.length} pieces` : `${rows.length} of ${total} pieces`} · ${equipped} equipped`
    : "No gear recorded yet.";
  if (!rows.length) {
    list.innerHTML = total ? "<p>No pieces match these filters.</p>" : "<p>No gear recorded yet. Add a piece on the Add tab.</p>";
    return;
  }
  list.innerHTML = "";
  for (const piece of rows) {
    const card = document.createElement("article");
    card.className = "card";
    const copies = Number(piece.quantity) > 1 ? ` ×${piece.quantity}` : "";
    const lines = piece.lines.map((line) => escapeHtml(formatLine(line))).join("<br>");
    const totals = rules.length
      ? `<p class="meta">Main + sub: ${rules.map((rule) => escapeHtml(formatStatTotal(rule.stat, pieceStatTotal(piece, rule.stat)))).join(" · ")}</p>`
      : "";
    const where = piece.assigned_to ? ` on ${piece.assigned_to}` : "";
    card.innerHTML = `<strong>${escapeHtml(setName(piece.set_id))} ${escapeHtml(piece.slot)}${escapeHtml(copies)}</strong>
      <p class="meta">${escapeHtml(piece.stars)}★ ${piece.enhance == null ? "" : `+${escapeHtml(piece.enhance)} `}${escapeHtml(piece.attack_type || "")}${escapeHtml(where)}</p>
      <p>${lines}</p>
      ${totals}
      <div class="row"><button type="button" data-edit>Edit</button><button type="button" data-delete>Delete</button></div>`;
    card.querySelector("[data-edit]").addEventListener("click", () => openEditor(piece));
    card.querySelector("[data-delete]").addEventListener("click", () => {
      state.gear = state.gear.filter((item) => item.id !== piece.id);
      saveStore();
      renderGear();
    });
    list.appendChild(card);
  }
}

function addMinFilter() {
  const row = document.createElement("div");
  row.className = "row min-filter";
  const ids = minStatIds();
  row.innerHTML = `<label>Stat <select data-min-stat>${statChoices(ids, ids.has("crit_rate") ? "crit_rate" : "")}</select></label>
    <label>At least <input data-min-value type="number" min="0" step="0.1" placeholder="50" /></label>
    <button type="button" data-remove-min>Remove</button>`;
  $("min-filters").appendChild(row);
  row.querySelector("[data-min-value]").focus();
}

$("filter-slot").addEventListener("change", renderGear);
$("filter-set").addEventListener("change", renderGear);
$("filter-main").addEventListener("change", renderGear);
$("add-min-filter").addEventListener("click", addMinFilter);
$("min-filters").addEventListener("input", renderGear);
$("min-filters").addEventListener("click", (event) => {
  const button = event.target.closest("[data-remove-min]");
  if (!button) return;
  button.closest(".min-filter").remove();
  renderGear();
});

function openEditor(piece) {
  state.editing = piece.id;
  const base = piece.lines.find((line) => line.kind === "base") || {};
  const main = piece.lines.find((line) => line.kind === "main") || {};
  const accessory = piece.slot === "accessory";
  $("editor-error").hidden = true;
  $("editor-fields").innerHTML = `
    <label>Equipment <select data-editor-slot>
      <option value="weapon"${piece.slot === "weapon" ? " selected" : ""}>Weapons</option>
      <option value="armor"${piece.slot === "armor" ? " selected" : ""}>Armor</option>
      <option value="accessory"${piece.slot === "accessory" ? " selected" : ""}>Accessories</option>
    </select></label>
    <div data-editor-body></div>`;
  const body = $("editor-fields").querySelector("[data-editor-body]");
  paintEditor(body, piece.slot, piece, base, main);
  $("editor-fields").querySelector("[data-editor-slot]").addEventListener("change", (event) => {
    const slot = event.target.value;
    const current = {
      set_id: body.querySelector("[data-set]")?.value || "",
      stars: body.querySelector("[data-stars]")?.value,
      enhance: body.querySelector("[data-enhance]")?.value,
      quantity: body.querySelector("[data-quantity]")?.value,
      lines: [],
    };
    paintEditor(body, slot, current, {}, {});
  });
  $("editor-form").dataset.slot = piece.slot;
  $("editor").showModal();
}

function paintEditor(body, slot, piece, base, main) {
  const accessory = slot === "accessory";
  body.innerHTML = `
    <label ${accessory ? "hidden" : ""}>Set <select data-set></select></label>
    <div class="grid-3">
      <label>Stars <input data-stars type="number" min="0" max="6" value="${piece.stars ?? 0}" /></label>
      <label>Enhance <input data-enhance type="number" min="0" max="15" value="${piece.enhance ?? ""}" /></label>
      <label>Copies <input data-quantity type="number" min="1" step="1" value="${piece.quantity || 1}" /></label>
    </div>
    <div data-base-row ${accessory ? "hidden" : ""}>
      <label>Base stat <select data-base-stat>${optionHtml(baseStats(slot), base.stat || "", slot === "weapon" ? "Physical or magic attack" : "Defense or HP")}</select></label>
      <label>Value <input data-base-value type="number" min="0" step="0.1" value="${base.value ?? ""}" /></label>
    </div>
    <label>Main stat <select data-main-stat>${optionHtml(mainStats(slot), main.stat || "", "Pick a main stat")}</select></label>
    <label>Value <input data-main-value type="number" min="0" step="0.1" value="${main.value ?? ""}" /></label>
    <div class="grid-2" data-subs></div>`;
  fillSetSelect(body.querySelector("[data-set]"), piece.set_id || "");
  buildSubFields(body, piece.lines || []);
  $("editor-form").dataset.slot = slot;
}

$("editor-cancel").addEventListener("click", () => $("editor").close());
$("editor-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const error = $("editor-error");
  try {
    const draft = readPiece($("editor-fields"));
    draft.id = state.editing;
    const clash = state.gear.find((piece) => piece.id !== draft.id && GearRules.sameEquipment(draft, piece));
    if (clash) throw new Error("That matches a piece already in the inventory.");
    const index = state.gear.findIndex((piece) => piece.id === draft.id);
    if (index < 0) throw new Error("That piece is no longer in the inventory.");
    draft.assigned_to = state.gear[index].assigned_to || "";
    state.gear[index] = draft;
    saveStore();
    $("editor").close();
    renderGear();
  } catch (caught) {
    error.hidden = false;
    error.textContent = caught.message || String(caught);
  }
});

function readPiece(root) {
  return readPieceFrom(root, root.dataset.slot || $("editor-form").dataset.slot);
}

function readPieceFrom(root, slot) {
  const stars = readNumber(root.querySelector("[data-stars]").value, "stars");
  const enhance = readNumber(root.querySelector("[data-enhance]").value, "enhance");
  const quantity = readNumber(root.querySelector("[data-quantity]").value, "copies");
  const lines = [];
  const baseStat = root.querySelector("[data-base-stat]")?.value || "";
  const baseValue = readNumber(root.querySelector("[data-base-value]")?.value || "", "the base stat");
  if (slot === "weapon" && !GearCatalog.attackKind(baseStat)) throw new Error("Choose physical or magic attack.");
  if (slot !== "accessory" && baseStat && baseValue != null) {
    lines.push({ kind: "base", place: "base", stat: baseStat, value: baseValue, unit: unitOf(baseStat) });
  }
  const mainStat = root.querySelector("[data-main-stat]").value;
  const mainValue = readNumber(root.querySelector("[data-main-value]").value, "the main stat");
  if (!mainStat || mainValue == null) throw new Error("Enter the main stat and its number.");
  lines.push({ kind: "main", place: "main", stat: mainStat, value: mainValue, unit: unitOf(mainStat) });
  const stats = [...root.querySelectorAll("[data-sub-stat]")];
  const values = [...root.querySelectorAll("[data-sub-value]")];
  stats.forEach((select, index) => {
    const value = readNumber(values[index].value, `substat ${index + 1}`);
    if (!select.value && value == null) return;
    if (!select.value || value == null) throw new Error(`Substat ${index + 1} needs both a stat and a number.`);
    lines.push({ kind: "sub", place: SUB_PLACES[index], stat: select.value, value, unit: unitOf(select.value) });
  });
  return GearRules.cleanPiece({
    slot,
    set_id: slot === "accessory" ? "" : root.querySelector("[data-set]")?.value || "",
    attack_type: slot === "weapon" ? GearCatalog.attackKind(baseStat) : "",
    stars: stars == null ? 0 : stars,
    enhance,
    quantity: quantity == null ? 1 : quantity,
    lines,
  });
}

$("export-gear").addEventListener("click", () => {
  const blob = new Blob([JSON.stringify({ gear: state.gear, sets: state.sets }, null, 2)], { type: "application/json" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "gear-optimizer-backup.json";
  link.click();
  URL.revokeObjectURL(link.href);
});

$("import-gear").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  event.target.value = "";
  if (!file) return;
  try {
    const payload = JSON.parse(await file.text());
    const incoming = Array.isArray(payload) ? payload : payload.gear;
    if (!Array.isArray(incoming)) throw new Error("That file has no gear list.");
    if (payload.sets) state.sets = GearCatalog.mergeSets(payload.sets);
    let added = 0;
    let merged = 0;
    for (const piece of incoming) {
      const draft = GearRules.cleanPiece(piece);
      draft.id = draft.id || newId();
      const match = state.gear.find((item) => item.id === draft.id || GearRules.sameEquipment(draft, item));
      if (match) {
        match.quantity = Math.max(Number(match.quantity) || 1, draft.quantity);
        merged += 1;
      } else {
        state.gear.push(draft);
        added += 1;
      }
    }
    saveStore();
    renderGear();
    $("gear-count").textContent = `Imported ${added} new pieces. ${merged} were already saved.`;
  } catch (error) {
    $("gear-count").textContent = error.message || "That file could not be read.";
  }
});

function renderSets() {
  const root = $("set-editor");
  if (root.childElementCount) return;
  for (const [id, spec] of Object.entries(state.sets)) {
    const block = document.createElement("div");
    block.className = "set-grid";
    block.innerHTML = `<strong>${escapeHtml(spec.name)}</strong>
      <label>2-piece <input data-set="${escapeHtml(id)}" data-tier="two" value="${escapeHtml(formatBonus(spec.two))}" /></label>
      <label>4-piece <input data-set="${escapeHtml(id)}" data-tier="four" value="${escapeHtml(formatBonus(spec.four))}" /></label>`;
    root.appendChild(block);
  }
}

function formatBonus(bonus) {
  return Object.entries(bonus).map(([stat, value]) => `${stat} ${value}`).join(", ");
}

function parseBonus(text) {
  const bonus = {};
  for (const part of text.split(",")) {
    const bits = part.trim().split(/\s+/);
    if (bits.length >= 2 && bits[0] && Number.isFinite(Number(bits[1]))) bonus[bits[0]] = Number(bits[1]);
  }
  return bonus;
}

$("save-sets").addEventListener("click", () => {
  const sets = GearCatalog.clone(state.sets);
  document.querySelectorAll("[data-tier]").forEach((input) => {
    sets[input.dataset.set][input.dataset.tier] = parseBonus(input.value);
  });
  state.sets = sets;
  saveStore();
  $("sets-message").textContent = "Saved set bonuses in this browser.";
});

function addTarget(target = { stat: "crit_rate", minimum: 0, mode: "maximize" }) {
  const item = document.createElement("li");
  item.className = "target";
  item.innerHTML = `<select class="stat" aria-label="Stat"></select>
    <div class="target-rule">
      <select class="mode" aria-label="Goal">
        <option value="minimum">At least</option>
        <option value="maximize">As high as possible</option>
      </select>
      <input class="minimum" type="number" step="0.1" value="${escapeHtml(target.minimum)}" aria-label="Amount" />
      <button type="button" class="remove">Remove</button>
    </div>`;
  const select = item.querySelector(".stat");
  select.innerHTML = GearCatalog.statList().map((stat) => `<option value="${escapeHtml(stat.id)}">${escapeHtml(stat.name)}</option>`).join("");
  select.value = target.stat;
  item.querySelector(".mode").value = target.mode;
  item.querySelector(".remove").addEventListener("click", () => item.remove());
  $("targets").appendChild(item);
}

$("add-target").addEventListener("click", () => addTarget());

function applyPreset(preset) {
  $("targets").innerHTML = "";
  for (const target of preset.targets) addTarget(target);
}

function renderSetChoices() {
  const options = `<option value="">Choose a set</option>${Object.entries(state.sets)
    .map(([id, spec]) => `<option value="${escapeHtml(id)}">${escapeHtml(spec.name)}</option>`)
    .join("")}`;
  $("set-a").innerHTML = options;
  $("set-b").innerHTML = options;
}

function renderPresets() {
  const root = $("presets");
  for (const preset of GearCatalog.PRESETS) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = preset.name;
    button.addEventListener("click", () => applyPreset(preset));
    root.appendChild(button);
  }
}

function readTargets() {
  return [...$("targets").children].map((item) => ({
    stat: item.querySelector(".stat").value,
    mode: item.querySelector(".mode").value,
    minimum: Number(item.querySelector(".minimum").value || 0),
  }));
}

function readBaseline() {
  const baseline = {};
  for (const part of $("baseline").value.split(",")) {
    const bits = part.trim().split(/\s+/);
    if (bits.length >= 2 && Number.isFinite(Number(bits[1]))) baseline[bits[0]] = Number(bits[1]);
  }
  return baseline;
}

$("run").addEventListener("click", async () => {
  const setIds = [$("set-a").value, $("set-b").value];
  if (!setIds[0] || !setIds[1]) {
    $("results").innerHTML = `<p class="bad">Choose both set effects before finding gear.</p>`;
    $("loadout-gear").innerHTML = "";
    return;
  }
  $("run").disabled = true;
  $("results").innerHTML = "<p>Finding gear…</p>";
  await new Promise((resolve) => setTimeout(resolve, 0));
  try {
    const result = GearSearch.optimize(
      state.gear,
      readTargets(),
      {
        weapon_slots: Number($("weapon-slots").value),
        armor_slots: Number($("armor-slots").value),
        accessory_slots: Number($("accessory-slots").value),
        attack_type: $("attack-type").value,
        baseline: readBaseline(),
        set_ids: setIds,
        two_combinations: $("two-combinations").checked,
      },
      state.sets,
    );
    renderResults(result);
  } catch (error) {
    $("results").innerHTML = `<p class="bad">${escapeHtml(error.message)}</p>`;
    $("loadout-gear").innerHTML = "";
  } finally {
    $("run").disabled = false;
  }
});

function renderResults(result) {
  const root = $("results");
  root.innerHTML = "";
  state.loadouts = result.loadouts;
  state.picked = 0;
  if (!result.loadouts.length) {
    const asked = [$("set-a").value, $("set-b").value].filter(Boolean);
    root.innerHTML = asked.length
      ? "<p>No combination gives those set effects with these slot counts.</p>"
      : "<p>No combination fits those slots. Record more gear or lower the slot counts.</p>";
    $("loadout-gear").innerHTML = "<p>The pieces for the selected option show up here.</p>";
    return;
  }
  result.loadouts.forEach((loadout, index) => {
    const block = document.createElement("article");
    block.className = "option";
    block.tabIndex = 0;
    block.setAttribute("role", "button");
    block.setAttribute("aria-pressed", index === 0 ? "true" : "false");
    const effects = loadout.sets.length ? loadout.sets.map((set) => `<p>${escapeHtml(setEffect(set))}</p>`).join("") : "<p>No set effect</p>";
    const high = loadout.targets.filter((target) => target.mode === "maximize");
    const highSum = high.reduce((sum, target) => sum + target.value, 0);
    const highNote = high.length ? `<p>As high as possible: ${Math.round(highSum * 100) / 100}</p>` : "";
    const goals = loadout.targets
      .map((target) => `<div class="${target.met ? "good" : "bad"}">${escapeHtml(statName(target.stat))} ${escapeHtml(target.value)}${target.mode === "minimum" ? ` / ${escapeHtml(target.minimum)}` : ""}</div>`)
      .join("");
    const totals = totalStats(loadout.combined);
    const title = result.two_combinations ? `Combination ${index + 1}` : `Option ${index + 1}`;
    const checked = Number(result.considered) === 1 ? "1 combination" : `${result.considered} combinations`;
    const narrowed = result.search === "exact" ? "" : " Highest pieces with these stats were kept.";
    block.innerHTML = `<h3>${title}</h3>${effects}${goals}${highNote}<h4>Total stats</h4>${totals}<p class="meta">Checked ${escapeHtml(checked)}.${escapeHtml(narrowed)}</p>`;
    block.addEventListener("click", () => chooseOption(index));
    block.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        chooseOption(index);
      }
    });
    root.appendChild(block);
  });
  if (result.two_combinations && result.loadouts.length < 2) {
    const note = document.createElement("p");
    note.textContent = "No second equip is left with these slot counts.";
    root.appendChild(note);
  }
  chooseOption(0);
}

function chooseOption(index) {
  state.picked = index;
  document.querySelectorAll("#results .option").forEach((item, itemIndex) => {
    const on = itemIndex === index;
    item.classList.toggle("is-on", on);
    item.setAttribute("aria-pressed", on ? "true" : "false");
  });
  renderEquipment(state.loadouts[index]);
}

function setEffect(set) {
  const bonus = Object.entries(set.bonus).map(([stat, value]) => `${statName(stat)} ${value}`).join(", ");
  return `${set.name} ${set.tier}-piece: ${bonus}`;
}

function totalStats(combined) {
  const order = GearCatalog.statList().map((stat) => stat.id);
  const lines = Object.entries(combined || {}).sort((a, b) => order.indexOf(a[0]) - order.indexOf(b[0]));
  if (!lines.length) return "<p>No stats.</p>";
  return lines.map(([stat, value]) => `<div>${escapeHtml(statName(stat))} ${escapeHtml(value)}</div>`).join("");
}

function orderedLines(lines) {
  const rank = { base: 0, main: 1, sub: 2 };
  return [...(lines || [])].sort((a, b) => (rank[a.kind] ?? 3) - (rank[b.kind] ?? 3));
}

function substatRolls(line) {
  if (line.kind !== "sub" || line.value == null || !line.stat) return "";
  const step = GearCatalog.STATS[line.stat]?.sub_step;
  if (!step) return "";
  const rolls = Math.round(Number(line.value) / step);
  if (!rolls) return "";
  const exact = Math.abs(Number(line.value) - rolls * step) < 0.05;
  const shown = exact ? String(rolls) : `~${rolls}`;
  return `<span class="rolls" title="${escapeHtml(rolls)} rolls">${escapeHtml(shown)}</span>`;
}

function renderEquipment(loadout) {
  const root = $("loadout-gear");
  root.innerHTML = "";
  if (!loadout) {
    root.innerHTML = "<p>The pieces for the selected option show up here.</p>";
    return;
  }
  for (const piece of loadout.pieces) {
    const block = document.createElement("article");
    block.className = "equip";
    const stats = orderedLines(piece.lines)
      .map((line) => `<li><span>${escapeHtml(lineText(line))}</span>${substatRolls(line)}</li>`)
      .join("");
    block.innerHTML = `<strong>${escapeHtml(setName(piece.set_id))} ${escapeHtml(piece.slot)}</strong><ul class="equip-stats">${stats}</ul>`;
    root.appendChild(block);
  }
}

function boot() {
  loadStore();
  fillSetSelect($("add-form").querySelector("[data-set]"), "");
  buildSubFields($("add-form"), []);
  selectSlot("weapon");
  renderSetChoices();
  renderPresets();
  applyPreset(GearCatalog.PRESETS[0]);
  renderGear();
}

boot();
