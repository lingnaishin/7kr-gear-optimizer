const assert = require("assert");
const { performance } = require("node:perf_hooks");
const catalog = require("../web/catalog.js");
const { optimize } = require("../web/optimizer.js");

const sets = catalog.defaultSets();
const setIds = Object.keys(sets);
const places = ["l1", "r1", "l2", "r2"];
const TIME_LIMIT_MS = 1000;

function rng(seed) {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let value = Math.imul(state ^ (state >>> 15), 1 | state);
    value = (value + Math.imul(value ^ (value >>> 7), 61 | value)) ^ value;
    return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
  };
}

function pick(random, list) {
  return list[Math.floor(random() * list.length)];
}

function unitOf(stat) {
  return catalog.STATS[stat].unit === "%" ? "%" : "";
}

function piece(id, slot, setId, lines) {
  return { id, slot, set_id: setId, attack_type: "", lines };
}

function line(kind, place, stat, value) {
  return { kind, place, stat, value, unit: unitOf(stat) };
}

function randomPiece(id, slot, setId, random) {
  const mains = slot === "weapon" ? catalog.WEAPON_MAIN_IDS : catalog.ARMOR_MAIN_IDS;
  const used = new Set();
  const main = pick(random, mains);
  used.add(main);
  const subs = [];
  while (subs.length < 4) {
    const stat = pick(random, catalog.SUB_IDS);
    if (used.has(stat)) continue;
    used.add(stat);
    subs.push(stat);
  }
  const lines = [line("main", "main", main, 4 + Math.floor(random() * 12))];
  subs.forEach((stat, index) => lines.push(line("sub", places[index], stat, 4 + Math.floor(random() * 12))));
  return piece(id, slot, setId, lines);
}

function inventory(seed) {
  const random = rng(seed);
  const pieces = [];
  for (const setId of setIds) {
    for (let index = 0; index < 100; index += 1) {
      pieces.push(randomPiece(`${setId}-weapon-${index}`, "weapon", setId, random));
      pieces.push(randomPiece(`${setId}-armor-${index}`, "armor", setId, random));
    }
  }
  return pieces;
}

function overwrite(pieces, id, lines) {
  const found = pieces.find((item) => item.id === id);
  assert.ok(found, id);
  found.lines = lines;
  return found;
}

function goalLines(primary, primaryValue, damage, hp) {
  return [
    line("main", "main", primary, primaryValue),
    line("sub", "l1", "crit_damage", damage),
    line("sub", "r1", "hp_pct", hp),
    line("sub", "l2", "def_pct", 5),
    line("sub", "r2", "speed", 4),
  ];
}

function idsOf(result) {
  return result.loadouts[0].pieces.map((item) => item.id).sort();
}

function timed(pieces, targets, options) {
  const started = performance.now();
  const result = optimize(pieces, targets, options, sets);
  return { result, ms: performance.now() - started };
}

const bag = inventory(20261214);
assert.strictEqual(bag.length, setIds.length * 200);
assert.strictEqual(setIds.length, 9);

for (const slot of ["weapon", "armor"]) {
  overwrite(bag, `assassin-${slot}-0`, goalLines("crit_rate", 40, 80, 5));
  overwrite(bag, `assassin-${slot}-1`, goalLines("crit_rate", 39, 79, 6));
}
overwrite(bag, "avenger-armor-0", goalLines("crit_rate", 40, 80, 7));
overwrite(bag, "avenger-armor-1", goalLines("crit_rate", 39, 79, 8));
for (const slot of ["weapon", "armor"]) {
  overwrite(bag, `gatekeeper-${slot}-0`, goalLines("block_rate", 30, 80, 5));
  overwrite(bag, `gatekeeper-${slot}-1`, goalLines("block_rate", 29, 79, 6));
}
overwrite(bag, "assassin-weapon-2", [line("main", "main", "hp_pct", 40)]);
overwrite(bag, "vanguard-weapon-0", goalLines("crit_rate", 90, 500, 9));

const tiny = [
  piece("junk-w", "weapon", "assassin", [line("main", "main", "hp_pct", 90)]),
  piece("real-w1", "weapon", "assassin", goalLines("crit_rate", 20, 15, 5)),
  piece("real-w2", "weapon", "assassin", goalLines("crit_rate", 10, 5, 6)),
  piece("junk-a", "armor", "assassin", [line("main", "main", "def_pct", 40)]),
  piece("real-a1", "armor", "assassin", goalLines("crit_rate", 20, 15, 7)),
  piece("real-a2", "armor", "assassin", goalLines("crit_rate", 10, 5, 8)),
  piece("outsider", "weapon", "vanguard", goalLines("crit_rate", 99, 99, 9)),
];
const filtered = timed(tiny, [
  { stat: "crit_rate", minimum: 0, mode: "minimum" },
  { stat: "crit_damage", minimum: 0, mode: "maximize" },
], { weapon_slots: 2, armor_slots: 2, set_ids: ["assassin", "assassin"] });
assert.strictEqual(filtered.result.considered, 1);
assert.deepStrictEqual(idsOf(filtered.result), ["real-a1", "real-a2", "real-w1", "real-w2"]);

const lesser = timed([
  piece("full-w", "weapon", "assassin", goalLines("crit_rate", 30, 40, 5)),
  piece("lesser-w", "weapon", "assassin", [line("main", "main", "crit_rate", 12)]),
  piece("none-w", "weapon", "assassin", [line("main", "main", "effect_res", 30)]),
  piece("full-a1", "armor", "assassin", goalLines("crit_rate", 24, 20, 6)),
  piece("full-a2", "armor", "assassin", goalLines("crit_rate", 22, 18, 7)),
], [
  { stat: "crit_rate", minimum: 0, mode: "minimum" },
  { stat: "crit_damage", minimum: 0, mode: "maximize" },
  { stat: "speed", minimum: 0, mode: "maximize" },
], { weapon_slots: 2, armor_slots: 2, set_ids: ["assassin", "assassin"] });
assert.deepStrictEqual(idsOf(lesser.result), ["full-a1", "full-a2", "full-w", "lesser-w"]);

const missingStat = timed([
  piece("pair-w1", "weapon", "assassin", goalLines("crit_rate", 30, 40, 5)),
  piece("pair-w2", "weapon", "assassin", goalLines("crit_rate", 28, 36, 6)),
  piece("bare-w", "weapon", "assassin", [line("main", "main", "hp_pct", 40)]),
  piece("pair-a1", "armor", "assassin", goalLines("crit_rate", 24, 20, 7)),
  piece("pair-a2", "armor", "assassin", goalLines("crit_rate", 22, 18, 8)),
], [
  { stat: "crit_rate", minimum: 0, mode: "minimum" },
  { stat: "crit_damage", minimum: 0, mode: "maximize" },
  { stat: "boss_dmg", minimum: 0, mode: "maximize" },
], { weapon_slots: 2, armor_slots: 2, set_ids: ["assassin", "assassin"] });
assert.deepStrictEqual(idsOf(missingStat.result), ["pair-a1", "pair-a2", "pair-w1", "pair-w2"]);
assert.strictEqual(missingStat.result.loadouts[0].targets.find((target) => target.stat === "boss_dmg").value, 0);

const filler = timed([
  piece("only-w", "weapon", "assassin", [line("main", "main", "crit_rate", 20), line("sub", "l1", "crit_damage", 30, "%")]),
  piece("empty-w", "weapon", "assassin", [line("main", "main", "effect_res", 25)]),
  piece("only-a1", "armor", "assassin", [line("main", "main", "crit_rate", 18), line("sub", "l1", "crit_damage", 20, "%")]),
  piece("only-a2", "armor", "assassin", [line("main", "main", "crit_rate", 16), line("sub", "l1", "crit_damage", 18, "%")]),
], [
  { stat: "crit_rate", minimum: 0, mode: "minimum" },
  { stat: "crit_damage", minimum: 0, mode: "maximize" },
], { weapon_slots: 2, armor_slots: 2, set_ids: ["assassin", "assassin"] });
assert.deepStrictEqual(idsOf(filler.result), ["empty-w", "only-a1", "only-a2", "only-w"]);

const scenarios = [
  {
    name: "assassin 4-piece, crit rate at least 100, crit damage as high as possible",
    targets: [
      { stat: "crit_rate", minimum: 100, mode: "minimum" },
      { stat: "crit_damage", minimum: 0, mode: "maximize" },
    ],
    options: { weapon_slots: 2, armor_slots: 2, set_ids: ["assassin", "assassin"] },
    ids: ["assassin-armor-0", "assassin-armor-1", "assassin-weapon-0", "assassin-weapon-1"],
    stat: "crit_rate",
    minimum: 100,
  },
  {
    name: "gatekeeper 4-piece, block rate at least 80, crit damage as high as possible",
    targets: [
      { stat: "block_rate", minimum: 80, mode: "minimum" },
      { stat: "crit_damage", minimum: 0, mode: "maximize" },
    ],
    options: { weapon_slots: 2, armor_slots: 2, set_ids: ["gatekeeper", "gatekeeper"] },
    ids: ["gatekeeper-armor-0", "gatekeeper-armor-1", "gatekeeper-weapon-0", "gatekeeper-weapon-1"],
    stat: "block_rate",
    minimum: 80,
  },
  {
    name: "assassin and avenger, crit rate at least 50, crit damage as high as possible",
    targets: [
      { stat: "crit_rate", minimum: 50, mode: "minimum" },
      { stat: "crit_damage", minimum: 0, mode: "maximize" },
    ],
    options: { weapon_slots: 2, armor_slots: 2, set_ids: ["assassin", "avenger"] },
    ids: ["assassin-weapon-0", "assassin-weapon-1", "avenger-armor-0", "avenger-armor-1"],
    stat: "crit_rate",
    minimum: 50,
  },
  {
    name: "assassin 4-piece, crit damage and speed as high as possible",
    targets: [
      { stat: "crit_damage", minimum: 0, mode: "maximize" },
      { stat: "speed", minimum: 0, mode: "maximize" },
    ],
    options: { weapon_slots: 2, armor_slots: 2, set_ids: ["assassin", "assassin"] },
    ids: ["assassin-armor-0", "assassin-armor-1", "assassin-weapon-0", "assassin-weapon-1"],
    highs: { crit_damage: 318, speed: 16 },
  },
  {
    name: "assassin 4-piece, crit rate at least 100, crit damage, speed, and hp as high as possible",
    targets: [
      { stat: "crit_rate", minimum: 100, mode: "minimum" },
      { stat: "crit_damage", minimum: 0, mode: "maximize" },
      { stat: "speed", minimum: 0, mode: "maximize" },
      { stat: "hp_pct", minimum: 0, mode: "maximize" },
    ],
    options: { weapon_slots: 2, armor_slots: 2, set_ids: ["assassin", "assassin"] },
    ids: ["assassin-armor-0", "assassin-armor-1", "assassin-weapon-0", "assassin-weapon-1"],
    stat: "crit_rate",
    minimum: 100,
    highs: { crit_damage: 318, speed: 16, hp_pct: 22 },
  },
  {
    name: "assassin 4-piece, crit rate at least 100, crit damage, speed, hp, and defense as high as possible",
    targets: [
      { stat: "crit_rate", minimum: 100, mode: "minimum" },
      { stat: "crit_damage", minimum: 0, mode: "maximize" },
      { stat: "speed", minimum: 0, mode: "maximize" },
      { stat: "hp_pct", minimum: 0, mode: "maximize" },
      { stat: "def_pct", minimum: 0, mode: "maximize" },
    ],
    options: { weapon_slots: 2, armor_slots: 2, set_ids: ["assassin", "assassin"] },
    ids: ["assassin-armor-0", "assassin-armor-1", "assassin-weapon-0", "assassin-weapon-1"],
    stat: "crit_rate",
    minimum: 100,
    highs: { crit_damage: 318, speed: 16, hp_pct: 22, def_pct: 20 },
  },
  {
    name: "assassin 4-piece, boss damage is missing so lesser pieces are used",
    targets: [
      { stat: "crit_rate", minimum: 100, mode: "minimum" },
      { stat: "crit_damage", minimum: 0, mode: "maximize" },
      { stat: "speed", minimum: 0, mode: "maximize" },
      { stat: "hp_pct", minimum: 0, mode: "maximize" },
      { stat: "boss_dmg", minimum: 0, mode: "maximize" },
    ],
    options: { weapon_slots: 2, armor_slots: 2, set_ids: ["assassin", "assassin"] },
    ids: ["assassin-armor-0", "assassin-armor-1", "assassin-weapon-0", "assassin-weapon-1"],
    stat: "crit_rate",
    minimum: 100,
    highs: { crit_damage: 318, speed: 16, hp_pct: 22, boss_dmg: 0 },
  },
];

for (const scenario of scenarios) {
  const run = timed(bag, scenario.targets, scenario.options);
  const result = run.result;
  console.log(`${scenario.name}: ${run.ms.toFixed(1)} ms, search=${result.search}, considered=${result.considered}`);
  assert.ok(run.ms < TIME_LIMIT_MS, `${scenario.name} took ${run.ms.toFixed(1)} ms`);
  assert.ok(result.loadouts.length >= 1, scenario.name);
  assert.deepStrictEqual(idsOf(result), scenario.ids, scenario.name);
  if (scenario.stat) {
    const goal = result.loadouts[0].targets.find((target) => target.stat === scenario.stat);
    assert.strictEqual(goal.met, true, scenario.name);
    assert.ok(goal.value >= scenario.minimum, scenario.name);
  }
  for (const [stat, value] of Object.entries(scenario.highs || {})) {
    const goal = result.loadouts[0].targets.find((target) => target.stat === stat);
    assert.strictEqual(goal.mode, "maximize", scenario.name);
    assert.strictEqual(goal.value, value, `${scenario.name} ${stat}`);
  }
  for (const item of result.loadouts[0].pieces) {
    assert.ok(scenario.options.set_ids.includes(item.set_id), item.id);
    const relevant = item.lines.some((row) => scenario.targets.some((target) => target.stat === row.stat && row.value > 0));
    assert.strictEqual(relevant, true, item.id);
  }
}

console.log("optimizer scale tests passed");
