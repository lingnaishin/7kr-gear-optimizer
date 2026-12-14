const assert = require("assert");
const { defaultSets } = require("../web/catalog.js");
const { sameEquipment, equipmentKey } = require("../web/gear.js");
const { optimize, setBonus } = require("../web/optimizer.js");

function line(kind, stat, value, unit = "%", place = "") {
  return { kind, place, stat, value, unit, icon_id: stat || place };
}

function piece(pid, slot, setId, lines) {
  return {
    id: pid,
    slot,
    set_id: setId,
    attack_type: "",
    lines: Object.entries(lines).map(([stat, value]) => ({ stat, value, unit: "%" })),
  };
}

function fullPiece(pid, slot = "weapon", setId = "assassin", main = 24, subs = [12, 8, 6, 4], base = 300) {
  return {
    id: pid,
    slot,
    set_id: setId,
    attack_type: "",
    lines: [
      line("base", "atk_flat", base, "", "base"),
      line("main", "crit_rate", main, "%", "main"),
      line("sub", "crit_damage", subs[0], "%", "l1"),
      line("sub", "speed", subs[1], "", "r1"),
      line("sub", "atk_pct", subs[2], "%", "l2"),
      line("sub", "hp_pct", subs[3], "%", "r2"),
    ],
  };
}

const sets = defaultSets();

const bonus = setBonus({ assassin: 4 }, sets);
assert.strictEqual(bonus.crit_rate, 30);
assert.strictEqual(bonus.ignore_def, 15);
assert.strictEqual(bonus.atk_pct, undefined);

const three = setBonus({ vanguard: 3 }, sets);
assert.strictEqual(three.all_atk_pct, 20);
assert.strictEqual(three.effect_hit, undefined);

const pairs = setBonus({ assassin: 2, guardian: 2 }, sets);
assert.strictEqual(pairs.crit_rate, 15);
assert.strictEqual(pairs.def_pct, 20);

function ids(result) {
  return result.loadouts[0].pieces.map((item) => item.id).sort();
}

let result = optimize(
  [
    piece("close", "weapon", "", { crit_rate: 90 }),
    piece("rich", "weapon", "", { crit_rate: 40, atk_pct: 80 }),
    piece("met", "weapon", "", { crit_rate: 100, atk_pct: 5 }),
  ],
  [
    { stat: "crit_rate", minimum: 100, mode: "minimum" },
    { stat: "atk_pct", minimum: 0, mode: "maximize" },
  ],
  { weapon_slots: 1, armor_slots: 0 },
  sets,
);
assert.deepStrictEqual(ids(result), ["met"]);

result = optimize(
  [
    piece("top_heavy", "weapon", "", { weakness_chance: 40, crit_damage: 6 }),
    piece("added", "weapon", "", { weakness_chance: 30, crit_damage: 36 }),
  ],
  [
    { stat: "weakness_chance", minimum: 0, mode: "maximize" },
    { stat: "crit_damage", minimum: 0, mode: "maximize" },
  ],
  { weapon_slots: 1, armor_slots: 0 },
  sets,
);
assert.deepStrictEqual(ids(result), ["added"]);
assert.strictEqual(result.loadouts[0].targets[0].value, 30);
assert.strictEqual(result.loadouts[0].targets[1].value, 36);

result = optimize(
  [
    piece("a1", "weapon", "avenger", { crit_rate: 40 }),
    piece("a2", "weapon", "avenger", { crit_rate: 30 }),
    piece("a3", "armor", "avenger", { crit_rate: 20 }),
    piece("a4", "armor", "avenger", { crit_rate: 10 }),
    piece("g1", "armor", "guardian", { crit_rate: 50 }),
  ],
  [{ stat: "crit_rate", minimum: 0, mode: "maximize" }],
  { weapon_slots: 2, armor_slots: 2, set_ids: ["avenger", "avenger"] },
  sets,
);
assert.deepStrictEqual(ids(result), ["a1", "a2", "a3", "a4"]);
assert.strictEqual(result.loadouts[0].sets[0].tier, 4);

const duo = [
  piece("w1", "weapon", "avenger", { crit_rate: 50 }),
  piece("w2", "weapon", "avenger", { crit_rate: 40 }),
  piece("a1", "armor", "avenger", { crit_rate: 30 }),
  piece("a2", "armor", "avenger", { crit_rate: 20 }),
  piece("a3", "armor", "avenger", { crit_rate: 19 }),
  piece("gw1", "weapon", "guardian", { crit_rate: 10 }),
  piece("gw2", "weapon", "guardian", { crit_rate: 9 }),
  piece("ga1", "armor", "guardian", { crit_rate: 8 }),
  piece("ga2", "armor", "guardian", { crit_rate: 7 }),
];
const single = optimize(duo, [{ stat: "crit_rate", minimum: 0, mode: "maximize" }], { weapon_slots: 2, armor_slots: 2 }, sets);
const shared = new Set(single.loadouts[1].pieces.map((item) => item.id));
assert.ok([...shared].some((id) => ["w1", "w2", "a1", "a2"].includes(id)));
result = optimize(duo, [{ stat: "crit_rate", minimum: 0, mode: "maximize" }], { weapon_slots: 2, armor_slots: 2, two_combinations: true }, sets);
const first = new Set(result.loadouts[0].pieces.map((item) => item.id));
const second = new Set(result.loadouts[1].pieces.map((item) => item.id));
assert.deepStrictEqual([...first].sort(), ["a1", "a2", "w1", "w2"]);
assert.deepStrictEqual([...second].sort(), ["a3", "ga1", "gw1", "gw2"]);
assert.strictEqual([...first].some((id) => second.has(id)), false);
assert.strictEqual(result.two_combinations, true);

result = optimize(
  [
    piece("a1", "weapon", "avenger", { crit_rate: 10 }),
    piece("a2", "weapon", "avenger", { crit_rate: 10 }),
    piece("g1", "armor", "guardian", { crit_rate: 10 }),
    piece("g2", "armor", "guardian", { crit_rate: 10 }),
    piece("v1", "armor", "vanguard", { crit_rate: 80 }),
  ],
  [{ stat: "crit_rate", minimum: 0, mode: "maximize" }],
  { weapon_slots: 2, armor_slots: 2, set_ids: ["avenger", "guardian"] },
  sets,
);
assert.deepStrictEqual(result.loadouts[0].sets.map((item) => item.set_id).sort(), ["avenger", "guardian"]);

result = optimize(
  [
    piece("closer", "weapon", "", { crit_rate: 90 }),
    piece("lure", "weapon", "", { crit_rate: 10, atk_pct: 500 }),
  ],
  [
    { stat: "crit_rate", minimum: 100, mode: "minimum" },
    { stat: "atk_pct", minimum: 0, mode: "maximize" },
  ],
  { weapon_slots: 1, armor_slots: 0 },
  sets,
);
assert.deepStrictEqual(ids(result), ["closer"]);
assert.strictEqual(result.loadouts[0].targets[0].met, false);

assert.strictEqual(sameEquipment(fullPiece("a", "weapon", "assassin", 24, [12, 8, 6, 4], 100), fullPiece("b", "weapon", "assassin", 24, [12, 8, 6, 4], 900)), true);
assert.strictEqual(equipmentKey(fullPiece("a", "weapon", "assassin", 24, [12, 8, 6, 4], 100)), equipmentKey(fullPiece("b", "weapon", "assassin", 24, [12, 8, 6, 4], 900)));
assert.strictEqual(sameEquipment(fullPiece("a", "weapon", "assassin"), fullPiece("b", "weapon", "guardian")), false);
assert.notStrictEqual(equipmentKey(fullPiece("a", "weapon", "assassin")), equipmentKey(fullPiece("b", "weapon", "guardian")));
assert.strictEqual(sameEquipment(fullPiece("a", "weapon"), fullPiece("b", "armor")), false);
const otherMain = fullPiece("b");
otherMain.lines[1] = line("main", "atk_pct", 24, "%", "main");
assert.strictEqual(sameEquipment(fullPiece("a"), otherMain), false);
for (let index = 0; index < 4; index += 1) {
  const subs = [12, 8, 6, 4];
  subs[index] = 99;
  assert.strictEqual(sameEquipment(fullPiece("a"), fullPiece("b", "weapon", "assassin", 24, subs)), false);
}
const swapped = fullPiece("b");
swapped.lines[2] = line("sub", "speed", 8, "", "l1");
swapped.lines[3] = line("sub", "crit_damage", 12, "%", "r1");
assert.strictEqual(sameEquipment(fullPiece("a"), swapped), false);
const missing = fullPiece("b");
missing.lines = missing.lines.filter((row) => row.place !== "r2");
assert.strictEqual(sameEquipment(fullPiece("a"), missing), false);

result = optimize(
  [fullPiece("copy-a", "weapon", "assassin", 30), fullPiece("copy-b", "weapon", "assassin", 30, [12, 8, 6, 4], 10), fullPiece("other", "weapon", "assassin", 20, [11, 8, 6, 4])],
  [{ stat: "crit_rate", minimum: 0, mode: "maximize" }],
  { weapon_slots: 2, armor_slots: 0 },
  sets,
);
assert.deepStrictEqual(ids(result), ["copy-a", "other"]);
assert.strictEqual(result.loadouts[0].targets[0].value, 65);

result = optimize(
  [fullPiece("left"), fullPiece("right", "weapon", "assassin", 24, [12, 8, 6, 9])],
  [{ stat: "crit_rate", minimum: 0, mode: "maximize" }],
  { weapon_slots: 2, armor_slots: 0 },
  sets,
);
assert.deepStrictEqual(ids(result), ["left", "right"]);

console.log("optimizer web tests passed");
