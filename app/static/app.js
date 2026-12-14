const state = { catalog: null, gear: [], slot: "weapon", editing: null, relearnRow: null, loadouts: [], picked: 0, pendingFile: null, skipped: new Set() };

const $ = (id) => document.getElementById(id);

async function api(path, options) {
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "Request failed");
  return data;
}

function statName(id) {
  const families = { atk: "Physical Attack", matk: "Magic Attack", all_atk: "All Attack", hp: "HP", def: "Defense" };
  return families[id] || state.catalog.stats.find((stat) => stat.id === id)?.name || id;
}

function baseAttackId(stat) {
  if (stat === "atk" || stat === "atk_flat" || stat === "atk_pct") return "atk";
  if (stat === "matk" || stat === "matk_flat" || stat === "matk_pct") return "matk";
  return "";
}

function setName(id) {
  return state.catalog.sets[id]?.name || id || "Unknown set";
}

function switchTab(name) {
  document.querySelectorAll(".tab").forEach((button) => {
    button.classList.toggle("is-on", button.dataset.tab === name);
  });
  for (const id of ["add", "inventory", "recommend"]) {
    $(id).hidden = id !== name;
  }
  if (name === "inventory") renderGear();
  if (name === "recommend") renderSets();
  if (name === "add" && !document.querySelector(".debug-aside [data-box]")) loadBoxPositions();
}

document.querySelectorAll(".tab").forEach((button) => {
  button.addEventListener("click", () => switchTab(button.dataset.tab));
});

document.querySelectorAll("[data-slot]").forEach((button) => {
  button.addEventListener("click", () => {
    selectSlot(button.dataset.slot);
    if (state.pendingFile && state.debugResult && !state.debugResult.gear_slot && !$("add").hidden) {
      previewFile(state.pendingFile);
      return;
    }
    if (state.debugResult && !$("add").hidden) renderDebug(state.debugResult);
  });
});

function selectSlot(slot) {
  state.slot = slot;
  document.querySelectorAll("[data-slot]").forEach((item) => item.classList.toggle("is-on", item.dataset.slot === state.slot));
}

$("upload").addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = $("shot").files[0];
  if (file) previewFile(file);
});

$("confirm-add").addEventListener("click", () => confirmAdd());

async function previewFile(file) {
  state.pendingFile = file;
  state.skipped = new Set();
  const body = new FormData();
  body.append("image", file);
  body.append("slot", state.slot);
  $("add-message").textContent = "Reading the screenshot…";
  $("add-error").hidden = true;
  $("confirm-add").disabled = true;
  try {
    renderDebug(await api("/api/debug/read", { method: "POST", body }));
  } catch (error) {
    $("add-message").textContent = error.message || String(error);
  }
}

async function confirmAdd() {
  if (!state.debugResult) return;
  const cards = confirmedCards();
  if (!cards.length) return;
  $("confirm-add").disabled = true;
  $("add-message").textContent = "Saving the cards…";
  $("add-error").hidden = true;
  try {
    const result = await api("/api/scan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slot: state.slot, cards }),
    });
    if (result.slot) selectSlot(result.slot);
    const already = result.duplicates ? ` ${result.duplicates} were already saved.` : "";
    $("add-message").textContent = `Added ${result.added}.${already}`;
    await refreshGear();
  } catch (error) {
    showError(error);
  } finally {
    $("confirm-add").disabled = !state.debugResult || !includedCards(state.debugResult).length;
  }
}

const NUMBER_PLACES = {
  base_l_num: "base",
  main_num: "main",
  l1_num: "l1",
  r1_num: "r1",
  l2_num: "l2",
  r2_num: "r2",
};

function chosenByToken() {
  const chosen = new Map();
  document.querySelectorAll("#debug-cards [data-confirmed]").forEach((row) => {
    if (row.dataset.token && row.dataset.confirmed) chosen.set(row.dataset.token, row.dataset.confirmed);
  });
  document.querySelectorAll("#unlabeled-list .unlabeled-row").forEach((row) => {
    const value = (row.querySelector("input")?.value || row.querySelector("select")?.value || "").trim();
    if (row.dataset.token && value) chosen.set(row.dataset.token, value);
  });
  return chosen;
}

function parseConfirmedNumber(text) {
  const unit = text.includes("%") ? "%" : "";
  const match = String(text).replace(/,/g, "").match(/\d+(?:\.\d+)?/);
  if (!match) return { value: null, unit, text };
  return { value: Number(match[0]), unit, text };
}

function numberPlace(card, slotName) {
  if (slotName === "base_num") return (card.lines || []).some((line) => line.place === "base_r") ? "base_r" : "base";
  return NUMBER_PLACES[slotName] || "";
}

function confirmedCards() {
  const chosen = chosenByToken();
  return includedCards(state.debugResult).map((card) => {
    const lines = (card.lines || []).map((line) => ({
      token: line.token || "",
      place: line.place || "",
      kind: line.kind || "",
      stat: line.token && chosen.has(line.token) ? chosen.get(line.token) : line.stat || "",
      value: line.value,
      unit: line.unit || "",
      text: line.text || "",
    }));
    for (const slot of card.slots || []) {
      if (slot.kind !== "number" || !slot.token || !chosen.has(slot.token)) continue;
      const place = numberPlace(card, slot.name);
      const parsed = parseConfirmedNumber(chosen.get(slot.token));
      const line = lines.find((item) => item.place === place);
      if (!line || parsed.value == null) continue;
      line.value = parsed.value;
      line.unit = parsed.unit;
      line.text = parsed.text;
    }
    const setId = card.set_token && chosen.has(card.set_token) ? chosen.get(card.set_token) : card.set_id || "";
    let attack = card.attack_type || "";
    const base = lines.find((line) => line.kind === "base" && line.place !== "base_r");
    const family = base ? baseAttackId(base.stat) : "";
    if (family === "atk") attack = "physical";
    if (family === "matk") attack = "magic";
    const enhanceSlot = (card.slots || []).find((slot) => slot.name === "enhance");
    let enhance = card.enhance;
    if (enhanceSlot?.token && chosen.has(enhanceSlot.token)) {
      const digits = String(chosen.get(enhanceSlot.token)).replace(/\D/g, "");
      enhance = digits ? Number(digits) : null;
    }
    return {
      index: cardIndex(card, 0),
      set_id: setId,
      attack_type: attack,
      stars: card.stars || 0,
      enhance,
      lines,
    };
  });
}

function showError(error) {
  const node = $("add-error");
  node.hidden = false;
  node.textContent = error.message || String(error);
}

async function refreshGear() {
  const data = await api("/api/gear");
  state.gear = data.gear;
  renderGear();
}

function statChoices(ids, selected = "") {
  const order = new Map(state.catalog.stats.map((stat, index) => [stat.id, index]));
  return [...ids]
    .sort((left, right) => (order.get(left) ?? 999) - (order.get(right) ?? 999))
    .map((id) => `<option value="${id}" ${id === selected ? "selected" : ""}>${statName(id)}</option>`)
    .join("");
}

function mainFilterIds() {
  const ids = new Set([...WEAPON_MAIN_IDS, ...ARMOR_MAIN_IDS, "atk_pct", "matk_pct", "atk_flat", "matk_flat"]);
  for (const piece of state.gear) {
    for (const line of piece.lines) {
      if (line.kind === "main" && line.stat) ids.add(line.stat);
    }
  }
  return ids;
}

function minStatIds() {
  const ids = new Set([...mainFilterIds(), ...SUB_IDS]);
  for (const piece of state.gear) {
    for (const line of piece.lines) {
      if (line.kind !== "base" && line.stat) ids.add(line.stat);
    }
  }
  return ids;
}

function fillGearFilters() {
  if (!state.catalog) return;
  const setSelect = $("filter-set");
  const mainSelect = $("filter-main");
  const currentSet = setSelect.value;
  const currentMain = mainSelect.value;
  const setIds = new Set(Object.keys(state.catalog.sets));
  for (const piece of state.gear) {
    if (piece.set_id) setIds.add(piece.set_id);
  }
  const named = [...setIds].map((id) => [id, setName(id)]).sort((left, right) => left[1].localeCompare(right[1]));
  const unknown = state.gear.some((piece) => !piece.set_id) ? `<option value="__none">Unknown set</option>` : "";
  setSelect.innerHTML = `<option value="">Any set</option>${named.map(([id, name]) => `<option value="${id}">${name}</option>`).join("")}${unknown}`;
  setSelect.value = [...setSelect.options].some((option) => option.value === currentSet) ? currentSet : "";
  mainSelect.innerHTML = `<option value="">Any main stat</option>${statChoices(mainFilterIds(), currentMain)}`;
  mainSelect.value = [...mainSelect.options].some((option) => option.value === currentMain) ? currentMain : "";
}

function pieceStatTotal(piece, statId) {
  return piece.lines.reduce((sum, line) => {
    if (line.kind === "base" || line.stat !== statId) return sum;
    return sum + Number(line.value || 0);
  }, 0);
}

function minRules() {
  return [...document.querySelectorAll(".min-filter")]
    .map((row) => ({
      stat: row.querySelector("[data-min-stat]").value,
      raw: row.querySelector("[data-min-value]").value,
    }))
    .filter((rule) => rule.stat && rule.raw !== "" && Number.isFinite(Number(rule.raw)))
    .map((rule) => ({ stat: rule.stat, minimum: Number(rule.raw) }));
}

function formatStatTotal(statId, total) {
  const unit = state.catalog.stats.find((stat) => stat.id === statId)?.unit || "";
  const rounded = Math.round(total * 10) / 10;
  const text = Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
  const suffix = unit === "%" ? "%" : unit === "turns" ? " turns" : "";
  return `${statName(statId)} ${text}${suffix}`;
}

function gearCountText(shown, equipped) {
  const total = state.gear.length;
  const pieces = shown === total ? `${shown} pieces` : `${shown} of ${total} pieces`;
  return `${pieces} · ${equipped} equipped`;
}

function renderGear() {
  const list = $("gear-list");
  if (!list || !state.catalog) return;
  fillGearFilters();
  const slot = $("filter-slot").value;
  const setId = $("filter-set").value;
  const main = $("filter-main").value;
  const rules = minRules();
  list.innerHTML = "";
  const rows = state.gear.filter((piece) => {
    if (slot && piece.slot !== slot) return false;
    if (setId === "__none") return !piece.set_id;
    if (setId && piece.set_id !== setId) return false;
    if (main && !piece.lines.some((line) => line.kind === "main" && line.stat === main)) return false;
    return rules.every((rule) => pieceStatTotal(piece, rule.stat) >= rule.minimum);
  });
  const equipped = rows.filter((piece) => piece.assigned_to).length;
  $("gear-count").textContent = state.gear.length ? gearCountText(rows.length, equipped) : "No gear recorded yet.";
  if (!rows.length) {
    list.innerHTML = state.gear.length
      ? "<p>No pieces match these filters.</p>"
      : "<p>No gear recorded yet. Paste a screenshot on the Add tab.</p>";
    return;
  }
  for (const piece of rows) {
    const card = document.createElement("article");
    card.className = "card";
    const copies = Number(piece.quantity) > 1 ? ` ×${piece.quantity}` : "";
    const lines = piece.lines
      .map((line) => `${line.kind}: ${line.value}${line.unit} ${line.stat ? statName(line.stat) : "unlabeled"}`)
      .join("<br>");
    const totals = rules.length
      ? `<p class="meta">Main + sub: ${rules.map((rule) => formatStatTotal(rule.stat, pieceStatTotal(piece, rule.stat))).join(" · ")}</p>`
      : "";
    card.innerHTML = `<img alt="${piece.slot} thumbnail" src="${piece.thumb}" />
      <div>
        <strong>${setName(piece.set_id)} ${piece.slot}${copies}</strong>
        <p class="meta">${piece.stars}★ ${piece.enhance == null ? "" : "+" + piece.enhance} ${piece.attack_type || ""} ${piece.assigned_to ? "on " + piece.assigned_to : ""}</p>
        <p>${lines}</p>
        ${totals}
        <div class="row"><button type="button" data-edit>Edit</button><button type="button" data-delete>Delete</button></div>
      </div>`;
    card.querySelector("[data-edit]").addEventListener("click", () => openEditor(piece));
    card.querySelector("[data-delete]").addEventListener("click", async () => {
      await api(`/api/gear/${piece.id}`, { method: "DELETE" });
      refreshGear();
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
  state.editing = piece;
  const sets = [`<option value="">Unknown set</option>`]
    .concat(Object.entries(state.catalog.sets).map(([id, spec]) => `<option value="${id}" ${id === piece.set_id ? "selected" : ""}>${spec.name}</option>`))
    .join("");
  const lines = piece.lines
    .map(
      (line, index) => `<label>${line.kind} ${line.value}${line.unit}
        <select data-line="${index}" data-kind="${line.kind}">${statOptionsSelected(line.stat, line.kind, piece.slot)}</select></label>`,
    )
    .join("");
  $("editor-fields").innerHTML = `
    <label>Set <select id="edit-set">${sets}</select></label>
    <label>Type <select id="edit-type">
      <option value="">Any</option>
      <option value="physical" ${piece.attack_type === "physical" ? "selected" : ""}>Physical</option>
      <option value="magic" ${piece.attack_type === "magic" ? "selected" : ""}>Magic</option>
    </select></label>
    <label>Enhance <input id="edit-enhance" type="number" min="0" max="15" value="${piece.enhance ?? ""}" /></label>
    ${lines}`;
  $("editor-fields").querySelectorAll("select[data-kind='base']").forEach((select) => {
    select.addEventListener("change", () => {
      const picked = baseAttackId(select.value);
      if (picked === "atk") $("edit-type").value = "physical";
      if (picked === "matk") $("edit-type").value = "magic";
    });
  });
  $("editor").showModal();
}

function statOptionsSelected(current, kind, gearSlot) {
  if (kind === "base" && gearSlot === "weapon") return baseAttackOptions(baseAttackId(current) === "matk" ? "matk_flat" : baseAttackId(current) === "atk" ? "atk_flat" : "");
  if (kind === "base" && gearSlot === "armor") return armorInnateOptions(current);
  const limited = kind === "main" ? mainStats(gearSlot) : kind === "sub" ? subStats() : null;
  const stats = limited || state.catalog.stats;
  const missing = current && !stats.some((stat) => stat.id === current);
  const extra = missing ? `<option value="${current}" selected>${statName(current)}</option>` : "";
  return extra + stats
    .map((stat) => `<option value="${stat.id}" ${stat.id === current ? "selected" : ""}>${stat.name}</option>`)
    .join("");
}

function armorInnateOptions(current) {
  const choices = [
    ["def_flat", "Defense"],
    ["hp_flat", "HP"],
  ];
  const known = choices.some(([id]) => id === current);
  const blank = known ? "" : `<option value="" selected>Defense or HP</option>`;
  return blank + choices.map(([id, label]) => `<option value="${id}" ${id === current ? "selected" : ""}>${label}</option>`).join("");
}

function baseAttackOptions(current) {
  const choices = [
    ["atk_flat", "Physical Attack"],
    ["matk_flat", "Magic Attack"],
  ];
  const known = choices.some(([id]) => id === current);
  const blank = known ? "" : `<option value="" selected>Physical or magic attack</option>`;
  return blank + choices.map(([id, label]) => `<option value="${id}" ${id === current ? "selected" : ""}>${label}</option>`).join("");
}

$("editor-cancel").addEventListener("click", () => $("editor").close());
$("editor-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const piece = state.editing;
  const lines = piece.lines.map((line, index) => ({ ...line, stat: $("editor-fields").querySelector(`[data-line="${index}"]`).value }));
  const enhance = $("edit-enhance").value;
  const base = lines.find((line) => line.kind === "base");
  const picked = piece.slot === "weapon" ? baseAttackId(base?.stat || "") : "";
  const attackType = picked === "atk" ? "physical" : picked === "matk" ? "magic" : $("edit-type").value;
  await api(`/api/gear/${piece.id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      set_id: $("edit-set").value,
      attack_type: attackType,
      enhance: enhance === "" ? null : Number(enhance),
      lines,
    }),
  });
  $("editor").close();
  refreshGear();
});

function renderSets() {
  const root = $("set-editor");
  if (root.childElementCount) return;
  for (const [id, spec] of Object.entries(state.catalog.sets)) {
    const block = document.createElement("div");
    block.className = "set-grid";
    block.innerHTML = `<strong>${spec.name}</strong>
      <label>2-piece <input data-set="${id}" data-tier="two" value="${formatBonus(spec.two)}" /></label>
      <label>4-piece <input data-set="${id}" data-tier="four" value="${formatBonus(spec.four)}" /></label>`;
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
    if (bits.length >= 2 && bits[0]) bonus[bits[0]] = Number(bits[1]);
  }
  return bonus;
}

$("save-sets").addEventListener("click", async () => {
  const sets = structuredClone(state.catalog.sets);
  document.querySelectorAll("[data-tier]").forEach((input) => {
    sets[input.dataset.set][input.dataset.tier] = parseBonus(input.value);
  });
  state.catalog.sets = await api("/api/sets", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(sets),
  });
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
      <input class="minimum" type="number" step="0.1" value="${target.minimum}" aria-label="Amount" />
      <button type="button" class="remove">Remove</button>
    </div>`;
  const select = item.querySelector(".stat");
  select.innerHTML = state.catalog.stats.map((stat) => `<option value="${stat.id}">${stat.name}</option>`).join("");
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
  const options = `<option value="">Any</option>${Object.entries(state.catalog.sets)
    .map(([id, spec]) => `<option value="${id}">${spec.name}</option>`)
    .join("")}`;
  $("set-a").innerHTML = options;
  $("set-b").innerHTML = options;
}

function renderPresets() {
  const root = $("presets");
  for (const preset of state.catalog.presets) {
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
    if (bits.length >= 2) baseline[bits[0]] = Number(bits[1]);
  }
  return baseline;
}

$("run").addEventListener("click", async () => {
  $("run").disabled = true;
  try {
    const result = await api("/api/optimize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        targets: readTargets(),
        weapon_slots: Number($("weapon-slots").value),
        armor_slots: Number($("armor-slots").value),
        accessory_slots: Number($("accessory-slots").value),
        attack_type: $("attack-type").value,
        baseline: readBaseline(),
        set_ids: [$("set-a").value, $("set-b").value].filter(Boolean),
        two_combinations: $("two-combinations").checked,
      }),
    });
    renderResults(result);
  } catch (error) {
    $("results").innerHTML = `<p class="bad">${error.message}</p>`;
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
    const effects = loadout.sets.length
      ? loadout.sets.map((set) => `<p>${setEffect(set)}</p>`).join("")
      : "<p>No set effect</p>";
    const high = loadout.targets.filter((target) => target.mode === "maximize");
    const highSum = high.reduce((sum, target) => sum + target.value, 0);
    const highNote = high.length
      ? `<p>As high as possible: ${Math.round(highSum * 100) / 100}</p>`
      : "";
    const goals = loadout.targets
      .map((target) => `<div class="${target.met ? "good" : "bad"}">${statName(target.stat)} ${target.value}${target.mode === "minimum" ? " / " + target.minimum : ""}</div>`)
      .join("");
    const totals = totalStats(loadout.combined);
    const title = result.two_combinations ? `Combination ${index + 1}` : `Option ${index + 1}`;
    block.innerHTML = `<h3>${title}</h3>${effects}${goals}${highNote}<h4>Total stats</h4>${totals}<p class="meta">Checked ${result.considered} combinations.</p>`;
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
  const bonus = Object.entries(set.bonus)
    .map(([stat, value]) => `${statName(stat)} ${value}`)
    .join(", ");
  return `${set.name} ${set.tier}-piece: ${bonus}`;
}

function totalStats(combined) {
  const order = new Map(state.catalog.stats.map((stat, index) => [stat.id, index]));
  const lines = Object.entries(combined || {}).sort((a, b) => (order.get(a[0]) ?? 99) - (order.get(b[0]) ?? 99));
  if (!lines.length) return "<p>No stats.</p>";
  return lines.map(([stat, value]) => `<div>${statName(stat)} ${value}</div>`).join("");
}

function orderedLines(lines) {
  const rank = { base: 0, main: 1, sub: 2 };
  return [...(lines || [])].sort((a, b) => (rank[a.kind] ?? 3) - (rank[b.kind] ?? 3));
}

function substatRolls(line) {
  if (line.kind !== "sub" || line.value == null || !line.stat) return "";
  const stat = state.catalog.stats.find((item) => item.id === line.stat);
  const step = stat && stat.sub_step;
  if (!step) return "";
  const rolls = Math.round(Number(line.value) / step);
  if (!rolls) return "";
  const exact = Math.abs(Number(line.value) - rolls * step) < 0.05;
  const shown = exact ? String(rolls) : `~${rolls}`;
  const each = `${step}${stat.unit || ""}`;
  const word = rolls === 1 ? "roll" : "rolls";
  return `<span class="rolls" title="${rolls} ${word}, ${each} each">${shown}</span>`;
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
      .map((line) => `<li><span>${line.value}${line.unit} ${line.stat ? statName(line.stat) : ""}</span>${substatRolls(line)}</li>`)
      .join("");
    block.innerHTML = `<img alt="${setName(piece.set_id)} ${piece.slot}" src="${piece.thumb}" /><div><strong>${setName(piece.set_id)} ${piece.slot}</strong><ul class="equip-stats">${stats}</ul></div>`;
    root.appendChild(block);
  }
}

document.addEventListener("paste", (event) => {
  const target = event.target;
  if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA") && target.type !== "file") return;
  const items = event.clipboardData ? [...event.clipboardData.items] : [];
  const image = items.find((item) => item.type.startsWith("image/"));
  if (!image) return;
  const file = image.getAsFile();
  if (!file || $("add").hidden) return;
  event.preventDefault();
  previewFile(file);
});

const WEAPON_MAIN_IDS = [
  "weakness_chance",
  "crit_rate",
  "crit_damage",
  "all_atk_pct",
  "all_atk_flat",
  "def_pct",
  "def_flat",
  "hp_pct",
  "hp_flat",
  "effect_hit",
];

const ARMOR_MAIN_IDS = [
  "dmg_reduction",
  "block_rate",
  "all_atk_pct",
  "all_atk_flat",
  "def_pct",
  "def_flat",
  "hp_pct",
  "hp_flat",
  "effect_res",
];

const SUB_IDS = [
  "all_atk_pct",
  "all_atk_flat",
  "def_pct",
  "def_flat",
  "hp_pct",
  "hp_flat",
  "crit_rate",
  "speed",
  "weakness_chance",
  "crit_damage",
  "effect_hit",
  "block_rate",
  "effect_res",
];

function statsById(ids) {
  return ids.map((id) => state.catalog.stats.find((stat) => stat.id === id)).filter(Boolean);
}

function mainStats(gearSlot) {
  const ids = gearSlot === "weapon" ? WEAPON_MAIN_IDS : gearSlot === "armor" ? ARMOR_MAIN_IDS : null;
  if (!ids) return null;
  return statsById(ids);
}

function subStats() {
  return statsById(SUB_IDS);
}

function armorInnateId(stat) {
  if (stat === "def" || stat === "def_flat" || stat === "def_pct") return "def";
  if (stat === "hp" || stat === "hp_flat" || stat === "hp_pct") return "hp";
  return "";
}

function learnStatOptions(role, current, gearSlot) {
  if (role === "base" && gearSlot === "armor") {
    const selected = armorInnateId(current);
    const choices = [
      ["def", "Defense"],
      ["hp", "HP"],
    ];
    const blank = selected ? "" : `<option value="" selected>Defense or HP</option>`;
    return (
      blank +
      choices.map(([id, label]) => `<option value="${id}" ${id === selected ? "selected" : ""}>${label}</option>`).join("")
    );
  }
  if (role === "base" && gearSlot === "weapon") {
    const selected = baseAttackId(current);
    const choices = [
      ["atk", "Physical Attack"],
      ["matk", "Magic Attack"],
    ];
    const blank = selected ? "" : `<option value="" selected>Physical or magic attack</option>`;
    return (
      blank +
      choices.map(([id, label]) => `<option value="${id}" ${id === selected ? "selected" : ""}>${label}</option>`).join("")
    );
  }
  const labels = {
    atk_flat: "Physical Attack (flat)",
    atk_pct: "Physical Attack %",
    matk_flat: "Magic Attack (flat)",
    matk_pct: "Magic Attack %",
    all_atk_flat: "All Attack (flat)",
    all_atk_pct: "All Attack %",
    hp_flat: "HP (flat)",
    hp_pct: "HP %",
    def_flat: "Defense (flat)",
    def_pct: "Defense %",
    dmg_reduction: "Damage Taken Reduction",
  };
  const mains = role === "main" ? mainStats(gearSlot) : null;
  if (mains) {
    const known = mains.some((stat) => stat.id === current);
    const blank = known ? "" : `<option value="" selected>Pick a main stat</option>`;
    return (
      blank +
      mains
        .map((stat) => `<option value="${stat.id}" ${stat.id === current ? "selected" : ""}>${labels[stat.id] || stat.name}</option>`)
        .join("")
    );
  }
  if (role === "sub") {
    const subs = subStats();
    const known = subs.some((stat) => stat.id === current);
    const blank = known ? "" : `<option value="" selected>Pick a substat</option>`;
    return (
      blank +
      subs
        .map((stat) => `<option value="${stat.id}" ${stat.id === current ? "selected" : ""}>${stat.name}</option>`)
        .join("")
    );
  }
  const first = ["atk_flat", "atk_pct", "matk_flat", "matk_pct", "all_atk_flat", "all_atk_pct", "hp_flat", "hp_pct", "def_flat", "def_pct"];
  const available = state.catalog.stats;
  const ordered = first
    .map((id) => available.find((stat) => stat.id === id))
    .filter(Boolean)
    .concat(available.filter((stat) => !first.includes(stat.id)));
  return ordered
    .map((stat) => `<option value="${stat.id}" ${stat.id === current ? "selected" : ""}>${labels[stat.id] || stat.name}</option>`)
    .join("");
}

function learnSetOptions(current) {
  const options = Object.entries(state.catalog.sets)
    .map(([id, spec]) => `<option value="${id}" ${id === current ? "selected" : ""}>${spec.name}</option>`)
    .join("");
  if (current) return options;
  return `<option value="" selected>Pick a set</option>${options}`;
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}

function detectedSlot(card) {
  if (card.slot === "weapon" || card.slot === "armor" || card.slot === "accessory") return card.slot;
  if (card.attack_type === "physical" || card.attack_type === "magic") return "weapon";
  const base = (card.lines || []).find((line) => line.kind === "base" || line.place === "base");
  if (base && baseAttackId(base.stat)) return "weapon";
  return "";
}

function specificStat(stat, unit) {
  const families = {
    atk: ["atk_pct", "atk_flat"],
    matk: ["matk_pct", "matk_flat"],
    all_atk: ["all_atk_pct", "all_atk_flat"],
    hp: ["hp_pct", "hp_flat"],
    def: ["def_pct", "def_flat"],
  };
  const pair = families[stat];
  if (!pair) return stat || "";
  return unit === "%" ? pair[0] : pair[1];
}

function learnField(kind, role, current, gearSlot) {
  if (kind === "number") {
    return `<input type="text" inputmode="decimal" placeholder="28%" maxlength="8" value="${escapeHtml(current || "")}" aria-label="Number" />`;
  }
  const options = kind === "set" ? learnSetOptions(current) : learnStatOptions(role, current, gearSlot);
  return `<select aria-label="Correction">${options}</select>`;
}

function correctionFields(kind, role, current, known, gearSlot) {
  if (known) return `<button type="button" data-report>Report error</button>`;
  return `<div class="row correct">${learnField(kind, role, current, gearSlot)}<button type="button" data-learn>Save and learn</button></div>`;
}

function placeLabel(line) {
  const names = {
    base: "Base",
    base_r: "Armor HP",
    main: "Main",
    l1: "Left sub",
    r1: "Right sub",
    l2: "Lower left",
    r2: "Lower right",
  };
  if (line.place && names[line.place]) return names[line.place];
  if (line.kind === "base") return "Base";
  if (line.kind === "main") return "Main";
  return "Substat";
}

function statCell(line, gearSlot, pending) {
  if (!line) return `<div class="stat-line empty"></div>`;
  const value = `${line.value ?? "?"}${line.unit}`;
  const name = line.stat ? statName(line.stat) : "unlabeled";
  if (!line.token) {
    return `<div class="stat-line ${line.kind}"><span class="stat-name">${escapeHtml(name)}</span><span class="value">${escapeHtml(value)}</span></div>`;
  }
  const current = specificStat(line.stat, line.unit);
  const role = line.kind === "main" || line.kind === "base" ? line.kind : line.role || "";
  if (!line.stat && pending) {
    pending.push({
      kind: "stat",
      role,
      current,
      gearSlot: gearSlot || "",
      token: line.token,
      icon: line.icon || "",
      label: `${placeLabel(line)} ${value}`,
    });
  }
  const report = line.stat ? correctionFields("stat", role, current, true, gearSlot) : "";
  return `<div class="learn stat-line ${line.kind}" data-kind="stat" data-token="${line.token}" data-role="${role}" data-current="${escapeHtml(current)}" data-gear-slot="${escapeHtml(gearSlot || "")}">
    <img alt="" src="${line.icon || ""}" />
    <span class="stat-name">${escapeHtml(name)}</span>
    <span class="value">${escapeHtml(value)}</span>
    ${report}
  </div>`;
}

function statBoard(lines, gearSlot, pending) {
  const places = ["base", "base_r", "main", "l1", "r1", "l2", "r2"];
  const placed = {};
  const spare = { base: [], main: [], sub: [] };
  const extra = [];
  for (const line of lines) {
    if (line.place && places.includes(line.place) && !placed[line.place]) {
      placed[line.place] = line;
    } else if (line.kind === "base" || line.kind === "main" || line.kind === "sub") {
      spare[line.kind].push(line);
    } else {
      extra.push(line);
    }
  }
  if (!placed.base && spare.base.length) placed.base = spare.base.shift();
  if (!placed.main && spare.main.length) placed.main = spare.main.shift();
  for (const place of ["l1", "r1", "l2", "r2"]) {
    if (!placed[place] && spare.sub.length) placed[place] = spare.sub.shift();
  }
  extra.push(...spare.base, ...spare.main, ...spare.sub);
  const subs = ["l1", "r1", "l2", "r2"].map((place) => statCell(placed[place], gearSlot, pending)).join("");
  const rest = extra.map((line) => statCell(line, gearSlot, pending)).join("");
  const innate = placed.base_r
    ? `<div class="stat-subs">${statCell(placed.base, gearSlot, pending)}${statCell(placed.base_r, gearSlot, pending)}</div>`
    : placed.base
      ? statCell(placed.base, gearSlot, pending)
      : "";
  return `<div class="stat-board">
    ${innate}
    ${placed.main ? statCell(placed.main, gearSlot, pending) : ""}
    <div class="stat-subs">${subs}</div>
    ${rest}
  </div>`;
}

function unlabeledRow(item) {
  const icon = item.icon ? `<img alt="" src="${item.icon}" />` : "<span></span>";
  const field = learnField(item.kind, item.role || "", item.kind === "number" ? "" : item.current || "", item.gearSlot || "");
  return `<div class="unlabeled-row" data-token="${escapeHtml(item.token)}" data-kind="${escapeHtml(item.kind)}" data-role="${escapeHtml(item.role || "")}" data-gear-slot="${escapeHtml(item.gearSlot || "")}">
    ${icon}
    <label>${escapeHtml(item.label)}${field}</label>
  </div>`;
}

function renderUnlabeled(groups) {
  const root = $("unlabeled-list");
  if (!root) return;
  const filled = (groups || []).filter((group) => group.items.length);
  if (!filled.length) {
    root.innerHTML = "";
    return;
  }
  root.innerHTML = `<h3>Unlabeled</h3><p class="lede">Choose each value, then save them together.</p>${filled
    .map(
      (group) => `<section class="unlabeled-card">
        <div class="unlabeled-head">
          <img alt="" src="${group.preview}" />
          <div><strong>Card ${group.index + 1}</strong><p class="meta">${escapeHtml(group.title)}</p></div>
        </div>
        ${group.items.map(unlabeledRow).join("")}
      </section>`,
    )
    .join("")}<button type="button" id="save-unlabeled" class="primary">Save all</button>`;
}

function cardIndex(card, index) {
  return Number.isInteger(card.index) ? card.index : index;
}

function includedCards(result) {
  return (result.cards || []).filter((card, index) => !state.skipped.has(cardIndex(card, index)));
}

function updateAddSummary(result) {
  const note = result.source === "outline"
    ? "Cropped on the card frame."
    : result.count
      ? "No single frame around this picture, so each card was taken from the purple stat bar."
      : "No equipment card was found.";
  const kept = includedCards(result).length;
  const leftOut = (result.cards || []).length - kept;
  const omitted = leftOut ? ` ${leftOut} left out.` : "";
  const piece = kept === 1 ? "piece" : "pieces";
  $("add-message").textContent = result.count
    ? `${note} ${kept} ${piece} will be added.${omitted} Check them, then add.`
    : note;
  $("confirm-add").disabled = kept === 0;
}

function renderDebug(result) {
  state.debugResult = result;
  if (result.gear_slot) selectSlot(result.gear_slot);
  updateAddSummary(result);
  const annotated = $("debug-annotated");
  annotated.hidden = !result.annotated;
  annotated.src = result.annotated || "";
  const root = $("debug-cards");
  root.innerHTML = "";
  const groups = [];
  result.cards.forEach((card, index) => {
    const article = document.createElement("article");
    const position = cardIndex(card, index);
    const leftOut = state.skipped.has(position);
    article.className = leftOut ? "card is-skipped" : "card";
    article.dataset.index = String(position);
    const gearSlot = detectedSlot(card) || state.slot;
    const pending = [];
    const lines = statBoard(card.lines, gearSlot, pending);
    if (card.set_token && !card.set_id) {
      const badge = (card.slots || []).find((slot) => slot.name === "badge");
      pending.push({
        kind: "set",
        role: "",
        current: "",
        gearSlot,
        token: card.set_token,
        icon: badge?.image || "",
        label: "Set badge",
      });
    }
    for (const slot of card.slots || []) {
      if (slot.kind === "number" && slot.token && !/\d/.test(slot.text || "")) {
        pending.push({
          kind: "number",
          role: "",
          current: "",
          gearSlot,
          token: slot.token,
          icon: slot.image || "",
          label: boxLabel(slot.name),
        });
      }
    }
    const setPicker = card.set_token
      ? `<div class="learn" data-kind="set" data-token="${card.set_token}" data-current="${escapeHtml(card.set_id || "")}"><p>${card.set_id ? setName(card.set_id) : "Set is unlabeled"}</p>${card.set_id ? correctionFields("set", "", card.set_id, true) : ""}</div>`
      : "";
    const slots = (card.slots || [])
      .map((slot) => {
        const teach = slot.kind === "number" && slot.token && /\d/.test(slot.text || "")
          ? correctionFields("number", "", slot.text, true)
          : "";
        const caption = `${slot.name} ${slot.text || (slot.stat ? statName(slot.stat) : "")}`;
        return `<figure class="learn" data-kind="${slot.kind || ""}" data-token="${slot.token || ""}" data-current="${escapeHtml(slot.text || "")}"><img alt="${slot.name}" src="${slot.image}" /><figcaption>${escapeHtml(caption)}</figcaption>${teach}</figure>`;
      })
      .join("");
    const title = `${setName(card.set_id)} ${card.attack_type || ""} ${card.stars}★ ${card.enhance == null ? "" : "+" + card.enhance}`;
    groups.push({ index: position, title, preview: card.preview || "", items: pending });
    article.innerHTML = `<img alt="Card framed for reading" src="${card.preview}" /><div><div class="row spread"><strong>${title}</strong><button type="button" data-skip>${leftOut ? "Include" : "Don't add"}</button></div>${setPicker}${lines || "<p>Nothing read.</p>"}<div class="debug-slots">${slots}</div></div>`;
    article.querySelectorAll("[data-report]").forEach((button) => {
      button.addEventListener("click", () => openRelearn(button.closest("[data-token]")));
    });
    article.querySelectorAll("[data-learn]").forEach((button) => {
      button.addEventListener("click", () => saveLearned(button));
    });
    article.querySelector("[data-skip]").addEventListener("click", () => toggleSkip(article));
    root.appendChild(article);
  });
  renderUnlabeled(groups);
  renderBoxes(result);
  if (result.inventory) renderInventory(result.inventory);
}

function toggleSkip(article) {
  const index = Number(article.dataset.index);
  if (state.skipped.has(index)) state.skipped.delete(index);
  else state.skipped.add(index);
  const leftOut = state.skipped.has(index);
  article.classList.toggle("is-skipped", leftOut);
  article.querySelector("[data-skip]").textContent = leftOut ? "Include" : "Don't add";
  if (state.debugResult) updateAddSummary(state.debugResult);
}

const BOX_LABELS = {
  base_icon: "Base icon",
  base_r_icon: "Armor HP icon",
  main_icon: "Main icon",
  l1_icon: "Left sub icon",
  r1_icon: "Right sub icon",
  l2_icon: "Lower left icon",
  r2_icon: "Lower right icon",
  base_num: "Base number",
  base_l_num: "Armor defense number",
  main_num: "Main number",
  l1_num: "Left sub number",
  r1_num: "Right sub number",
  l2_num: "Lower left number",
  r2_num: "Lower right number",
  enhance: "Enhance",
  badge: "Set badge",
  stars: "Stars",
};

function boxLabel(name) {
  return BOX_LABELS[name] || name;
}

function shiftText(value) {
  const percent = Math.round(value * 1000) / 10;
  return `${percent > 0 ? "+" : ""}${percent}%`;
}

async function loadBoxPositions() {
  try {
    const [slots, frame] = await Promise.all([api("/api/debug/slots"), api("/api/debug/inventory")]);
    renderBoxes(slots);
    renderInventory(frame.inventory);
  } catch (error) {
    $("add-message").textContent = error.message || String(error);
  }
}

function percentValue(value) {
  return Math.round(value * 1000) / 10;
}

function renderInventory(frame) {
  const root = $("inventory-box");
  if (!root || !frame) return;
  root.innerHTML = `<h3>Inventory card</h3>
    <p class="lede">Moves every card box in the screenshot together.</p>
    <div class="box-row">
      <div class="inventory-edit">
        <label>x % <input id="inventory-x" type="number" step="0.1" min="-35" max="35" value="${percentValue(frame.x)}" aria-label="Whole card x percent" /></label>
        <label>y % <input id="inventory-y" type="number" step="0.1" min="-35" max="35" value="${percentValue(frame.y)}" aria-label="Whole card y percent" /></label>
      </div>
      <div class="nudge">
        <button type="button" data-axis="x" data-delta="-0.01" aria-label="Move inventory cards left">←</button>
        <button type="button" data-axis="x" data-delta="0.01" aria-label="Move inventory cards right">→</button>
        <button type="button" data-axis="y" data-delta="-0.01" aria-label="Move inventory cards up">↑</button>
        <button type="button" data-axis="y" data-delta="0.01" aria-label="Move inventory cards down">↓</button>
      </div>
    </div>
    <button type="button" id="reset-inventory">Reset card box</button>`;
}

$("inventory-box").addEventListener("change", async (event) => {
  if (event.target.tagName !== "INPUT") return;
  const x = Number($("inventory-x").value);
  const y = Number($("inventory-y").value);
  if (!Number.isFinite(x) || !Number.isFinite(y)) return;
  try {
    const result = await api("/api/debug/inventory", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ x, y }),
    });
    if (result.cards) renderDebug(result);
    else if (result.inventory) renderInventory(result.inventory);
  } catch (error) {
    $("add-message").textContent = error.message || String(error);
  }
});

$("inventory-box").addEventListener("click", async (event) => {
  const button = event.target.closest("button");
  if (!button || button.disabled) return;
  const reset = button.id === "reset-inventory";
  button.disabled = true;
  try {
    const result = await api("/api/debug/inventory", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(reset ? { reset: true } : { axis: button.dataset.axis, delta: Number(button.dataset.delta) }),
    });
    if (result.cards) renderDebug(result);
    else if (result.inventory) renderInventory(result.inventory);
  } catch (error) {
    $("add-message").textContent = error.message || String(error);
    button.disabled = false;
  }
});

function renderBoxes(result) {
  const root = document.querySelector(".debug-aside");
  if (!root || !result.boxes) return;
  const crops = {};
  const first = (result.cards || [])[0];
  for (const slot of first?.slots || []) crops[slot.name] = slot.image;
  const rows = result.boxes
    .map((box) => {
      const label = boxLabel(box.name);
      const thumb = crops[box.name] ? `<img alt="" src="${crops[box.name]}" />` : "";
      return `<div class="box-row" data-box="${box.name}">
        ${thumb}
        <div><strong>${label}</strong><p class="meta">x ${shiftText(box.x)} · y ${shiftText(box.y)}</p></div>
        <div class="nudge">
          <button type="button" data-axis="x" data-delta="-0.01" aria-label="Move ${label} left">←</button>
          <button type="button" data-axis="x" data-delta="0.01" aria-label="Move ${label} right">→</button>
          <button type="button" data-axis="y" data-delta="-0.01" aria-label="Move ${label} up">↑</button>
          <button type="button" data-axis="y" data-delta="0.01" aria-label="Move ${label} down">↓</button>
        </div>
      </div>`;
    })
    .join("");
  root.innerHTML = `<h3>Box positions</h3><p class="lede">Each nudge moves that box by 1% of the card. The middle card updates.</p>${rows}<button type="button" id="reset-boxes">Reset all boxes</button>`;
}

document.querySelector(".debug-aside").addEventListener("click", async (event) => {
  const button = event.target.closest("button");
  if (!button || button.disabled) return;
  const reset = button.id === "reset-boxes";
  const row = button.closest("[data-box]");
  if (!reset && !row) return;
  button.disabled = true;
  try {
    const result = await api("/api/debug/slots", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(
        reset
          ? { reset: true }
          : { name: row.dataset.box, axis: button.dataset.axis, delta: Number(button.dataset.delta) },
      ),
    });
    if (result.cards) renderDebug(result);
    else renderBoxes(result);
  } catch (error) {
    $("add-message").textContent = error.message || String(error);
    button.disabled = false;
  }
});

function learnedMessage(kind, relearn, count) {
  if (kind === "number") return relearn ? "Corrected this number. The next card uses it." : "Learned this number.";
  if (kind === "set") return relearn ? "Corrected this set badge." : "Learned this set badge.";
  return `${relearn ? "Corrected" : "Learned"} this outline. ${count} saved piece${count === 1 ? "" : "s"} updated.`;
}

function relearnCaption(row) {
  if (row.dataset.kind === "stat") {
    const name = row.querySelector(".stat-name")?.textContent || "Stat";
    const value = row.querySelector(".value")?.textContent || "";
    return `${name} ${value}`.trim();
  }
  if (row.dataset.kind === "set") return row.querySelector("p")?.textContent || "Set badge";
  return row.querySelector("figcaption")?.textContent || "Number";
}

function openRelearn(row) {
  if (!row) return;
  state.relearnRow = row;
  $("relearn-caption").textContent = relearnCaption(row);
  $("relearn-field").innerHTML = learnField(row.dataset.kind, row.dataset.role || "", row.dataset.current || "", row.dataset.gearSlot || "");
  $("relearn-error").hidden = true;
  $("relearn-error").textContent = "";
  $("relearn-save").disabled = false;
  $("relearn").showModal();
}

function showSetName(row, label) {
  if (!row || row.dataset.kind !== "set" || !label) return;
  const name = row.querySelector("p");
  if (name) name.textContent = label;
}

function showLearned(row, message) {
  const note = document.createElement("p");
  note.className = "good";
  note.textContent = message;
  row.appendChild(note);
  const report = row.querySelector("[data-report]");
  if (report) report.hidden = true;
}

function showToast(message) {
  let toast = $("toast");
  if (!toast) {
    toast = document.createElement("p");
    toast.id = "toast";
    toast.setAttribute("role", "status");
    document.body.appendChild(toast);
  }
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => {
    toast.hidden = true;
  }, 1000);
}

$("relearn-cancel").addEventListener("click", () => $("relearn").close());
$("relearn-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const row = state.relearnRow;
  const field = $("relearn-field");
  const value = (field.querySelector("input")?.value || field.querySelector("select")?.value || "").trim();
  const error = $("relearn-error");
  if (!row?.dataset.token || !value) {
    error.hidden = false;
    error.textContent = "Choose the correct value.";
    return;
  }
  const button = $("relearn-save");
  button.disabled = true;
  try {
    const result = await api("/api/debug/learn", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token: row.dataset.token, kind: row.dataset.kind, value, relearn: true }),
    });
    const message = learnedMessage(row.dataset.kind, true, result.updated || 0);
    const picked = field.querySelector("select")?.selectedOptions[0]?.textContent;
    row.dataset.confirmed = value;
    showSetName(row, picked);
    showLearned(row, message);
    $("relearn").close();
    if (row.dataset.kind === "stat") refreshGear();
    showToast(message);
  } catch (err) {
    button.disabled = false;
    error.hidden = false;
    error.textContent = err.message || String(err);
  }
});

function chosenLabel(row) {
  return row.querySelector("select")?.selectedOptions[0]?.textContent || row.querySelector("input")?.value || "";
}

function showLearnedOnCard(token, kind, label, value) {
  document.querySelectorAll("#debug-cards [data-token]").forEach((match) => {
    if (match.dataset.token !== token || !label) return;
    if (value) match.dataset.confirmed = value;
    if (kind === "set") {
      const name = match.querySelector("p");
      if (name) name.textContent = label;
    } else if (kind === "stat") {
      const name = match.querySelector(".stat-name");
      if (name) name.textContent = label;
    }
  });
}

async function saveAllUnlabeled() {
  const button = $("save-unlabeled");
  if (!button || button.disabled) return;
  const rows = [...document.querySelectorAll("#unlabeled-list .unlabeled-row:not(.is-learned)")];
  const ready = rows.flatMap((row) => {
    const value = (row.querySelector("input")?.value || row.querySelector("select")?.value || "").trim();
    return value ? [{ row, value, label: chosenLabel(row) }] : [];
  });
  if (!ready.length) {
    $("add-message").textContent = "Choose the unlabeled values, then save.";
    return;
  }
  button.disabled = true;
  let learned = 0;
  let stats = false;
  try {
    for (const item of ready) {
      await api("/api/debug/learn", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          token: item.row.dataset.token,
          kind: item.row.dataset.kind,
          value: item.value,
          relearn: false,
        }),
      });
      item.row.classList.add("is-learned");
      const field = item.row.querySelector("select, input");
      if (field) field.disabled = true;
      item.row.querySelector("label")?.insertAdjacentHTML("beforeend", `<span class="good">Saved</span>`);
      showLearnedOnCard(item.row.dataset.token, item.row.dataset.kind, item.label, item.value);
      if (item.row.dataset.kind === "stat") stats = true;
      learned += 1;
    }
  } catch (error) {
    $("add-message").textContent = error.message || String(error);
  }
  if (stats) {
    try {
      await refreshGear();
    } catch (error) {
      $("add-message").textContent = error.message || String(error);
    }
  }
  const remaining = document.querySelectorAll("#unlabeled-list .unlabeled-row:not(.is-learned)").length;
  if (learned) {
    const message = remaining ? `Learned ${learned}. ${remaining} still unlabeled.` : `Learned ${learned}.`;
    showToast(message);
  }
  if (!remaining) button.textContent = "Saved";
  else button.disabled = false;
}

$("unlabeled-list").addEventListener("click", (event) => {
  if (event.target.closest("#save-unlabeled")) saveAllUnlabeled();
});

async function saveLearned(button) {
  const row = button.closest("[data-token]");
  const token = row?.dataset.token;
  const value = (row.querySelector("input")?.value || row.querySelector("select")?.value || "").trim();
  if (!token || !value) return;
  button.disabled = true;
  try {
    const result = await api("/api/debug/learn", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token, kind: row.dataset.kind, value, relearn: false }),
    });
    const message = learnedMessage(row.dataset.kind, false, result.updated || 0);
    row.dataset.confirmed = value;
    button.textContent = "Learned";
    showSetName(row, row.querySelector("select")?.selectedOptions[0]?.textContent);
    if (row.dataset.role === "base") {
      const picked = row.querySelector("select")?.selectedOptions[0]?.textContent;
      const name = row.querySelector(".stat-name");
      if (picked && name) name.textContent = picked;
    }
    if (row.dataset.kind === "stat") refreshGear();
    showToast(message);
  } catch (error) {
    button.disabled = false;
    $("add-message").textContent = error.message || String(error);
  }
}

async function boot() {
  state.catalog = await api("/api/catalog");
  renderSetChoices();
  renderPresets();
  applyPreset(state.catalog.presets[0]);
  await loadBoxPositions();
  await refreshGear();
}

boot().catch(showError);
