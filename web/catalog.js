/* Gear sets, stats, and recommendation presets.
   Set numbers follow the public November 2026 guide. A 4-piece bonus
   replaces the 2-piece bonus. */
(function (root, factory) {
  const api = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.GearCatalog = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  const STATS = {
    atk_flat: { name: "Physical Attack", unit: "" },
    atk_pct: { name: "Physical Attack %", unit: "%" },
    matk_flat: { name: "Magic Attack", unit: "" },
    matk_pct: { name: "Magic Attack %", unit: "%" },
    all_atk_flat: { name: "All Attack", unit: "", sub_step: 50 },
    all_atk_pct: { name: "All Attack %", unit: "%", sub_step: 5 },
    hp_flat: { name: "HP", unit: "", sub_step: 180 },
    hp_pct: { name: "HP %", unit: "%", sub_step: 5 },
    def_flat: { name: "Defense", unit: "", sub_step: 30 },
    def_pct: { name: "Defense %", unit: "%", sub_step: 5 },
    crit_rate: { name: "Crit Rate", unit: "%", sub_step: 4 },
    crit_damage: { name: "Crit Damage", unit: "%", sub_step: 6 },
    weakness_chance: { name: "Weakness Hit Chance", unit: "%", sub_step: 5 },
    weakness_damage: { name: "Weakness Hit Damage", unit: "%" },
    speed: { name: "Speed", unit: "", sub_step: 4 },
    block_rate: { name: "Block Rate", unit: "%", sub_step: 4 },
    block_reduction: { name: "Block Damage Reduction", unit: "%" },
    dmg_dealt: { name: "Damage Dealt", unit: "%" },
    boss_dmg: { name: "Boss Damage", unit: "%" },
    ignore_def: { name: "Ignore Defense", unit: "%" },
    effect_hit: { name: "Effect Hit Rate", unit: "%", sub_step: 5 },
    effect_res: { name: "Effect Resistance", unit: "%", sub_step: 5 },
    effect_prob: { name: "Effect Probability", unit: "%" },
    healing_received: { name: "Healing Received", unit: "%" },
    dmg_reduction: { name: "Damage Reduction", unit: "%" },
    cc_immunity: { name: "CC Immunity", unit: "turns" },
  };

  const SPLIT_STATS = {
    atk: ["atk_pct", "atk_flat"],
    matk: ["matk_pct", "matk_flat"],
    all_atk: ["all_atk_pct", "all_atk_flat"],
    hp: ["hp_pct", "hp_flat"],
    def: ["def_pct", "def_flat"],
  };

  const PHYSICAL_ATTACK = { atk: 1, atk_flat: 1, atk_pct: 1 };
  const MAGIC_ATTACK = { matk: 1, matk_flat: 1, matk_pct: 1 };

  const DEFAULT_SETS = {
    vanguard: { name: "Vanguard", two: { all_atk_pct: 20 }, four: { all_atk_pct: 45, effect_hit: 20 } },
    bounty_tracker: { name: "Bounty Tracker", two: { weakness_chance: 15 }, four: { weakness_chance: 35, weakness_damage: 35 } },
    paladin: { name: "Paladin", two: { hp_pct: 17 }, four: { hp_pct: 40, healing_received: 20 } },
    gatekeeper: { name: "Gatekeeper", two: { block_rate: 15 }, four: { block_rate: 30, block_reduction: 10 } },
    guardian: { name: "Guardian", two: { def_pct: 20 }, four: { def_pct: 45, effect_res: 20 } },
    assassin: { name: "Assassin", two: { crit_rate: 15 }, four: { crit_rate: 30, ignore_def: 15 } },
    avenger: { name: "Avenger", two: { dmg_dealt: 15 }, four: { dmg_dealt: 30, boss_dmg: 40 } },
    spellweaver: { name: "Spellweaver", two: { effect_hit: 17 }, four: { effect_hit: 35, effect_prob: 10 } },
    orchestrator: { name: "Orchestrator", two: { effect_res: 17 }, four: { effect_res: 35, cc_immunity: 1 } },
  };

  const PRESETS = [
    {
      id: "pve_boss",
      name: "PvE boss dealer",
      targets: [
        { stat: "crit_rate", minimum: 100, mode: "minimum" },
        { stat: "weakness_chance", minimum: 0, mode: "maximize" },
        { stat: "crit_damage", minimum: 0, mode: "maximize" },
        { stat: "boss_dmg", minimum: 0, mode: "maximize" },
        { stat: "all_atk_pct", minimum: 0, mode: "maximize" },
      ],
    },
    {
      id: "pvp_attacker",
      name: "PvP attacker",
      targets: [
        { stat: "speed", minimum: 0, mode: "maximize" },
        { stat: "crit_rate", minimum: 100, mode: "minimum" },
        { stat: "weakness_chance", minimum: 0, mode: "maximize" },
        { stat: "crit_damage", minimum: 0, mode: "maximize" },
        { stat: "all_atk_pct", minimum: 0, mode: "maximize" },
      ],
    },
    {
      id: "support",
      name: "Support",
      targets: [
        { stat: "effect_res", minimum: 0, mode: "maximize" },
        { stat: "hp_pct", minimum: 0, mode: "maximize" },
        { stat: "block_rate", minimum: 0, mode: "maximize" },
        { stat: "speed", minimum: 0, mode: "maximize" },
        { stat: "def_pct", minimum: 0, mode: "maximize" },
      ],
    },
    {
      id: "tank",
      name: "Tank",
      targets: [
        { stat: "block_rate", minimum: 0, mode: "maximize" },
        { stat: "def_pct", minimum: 0, mode: "maximize" },
        { stat: "hp_pct", minimum: 0, mode: "maximize" },
        { stat: "dmg_reduction", minimum: 0, mode: "maximize" },
        { stat: "effect_res", minimum: 0, mode: "maximize" },
      ],
    },
  ];

  const WEAPON_MAIN_IDS = [
    "weakness_chance", "crit_rate", "crit_damage", "all_atk_pct", "all_atk_flat",
    "def_pct", "def_flat", "hp_pct", "hp_flat", "effect_hit",
  ];
  const ARMOR_MAIN_IDS = [
    "dmg_reduction", "block_rate", "all_atk_pct", "all_atk_flat",
    "def_pct", "def_flat", "hp_pct", "hp_flat", "effect_res",
  ];
  const SUB_IDS = [
    "all_atk_pct", "all_atk_flat", "def_pct", "def_flat", "hp_pct", "hp_flat",
    "crit_rate", "speed", "weakness_chance", "crit_damage", "effect_hit",
    "block_rate", "effect_res",
  ];

  function clone(value) {
    return JSON.parse(JSON.stringify(value));
  }

  function statList() {
    return Object.keys(STATS).map((id) => ({ id, ...STATS[id] }));
  }

  function defaultSets() {
    return clone(DEFAULT_SETS);
  }

  function attackKind(stat) {
    if (PHYSICAL_ATTACK[stat]) return "physical";
    if (MAGIC_ATTACK[stat]) return "magic";
    return "";
  }

  function normalizeStat(kind, stat, unit) {
    stat = String(stat || "").trim();
    if (!stat) return "";
    if (SPLIT_STATS[stat]) stat = unit === "%" ? SPLIT_STATS[stat][0] : SPLIT_STATS[stat][1];
    if ((kind || "") === "sub" && (stat === "atk_flat" || stat === "atk_pct")) {
      stat = stat === "atk_pct" ? "all_atk_pct" : "all_atk_flat";
    }
    return stat;
  }

  function mergeSets(overrides) {
    const sets = defaultSets();
    if (!overrides || typeof overrides !== "object") return sets;
    for (const key of Object.keys(DEFAULT_SETS)) {
      const incoming = overrides[key];
      if (!incoming || typeof incoming !== "object") continue;
      sets[key].name = String(incoming.name || sets[key].name);
      if (incoming.two && typeof incoming.two === "object") {
        sets[key].two = {};
        for (const [stat, value] of Object.entries(incoming.two)) sets[key].two[stat] = Number(value);
      }
      if (incoming.four && typeof incoming.four === "object") {
        sets[key].four = {};
        for (const [stat, value] of Object.entries(incoming.four)) sets[key].four[stat] = Number(value);
      }
    }
    return sets;
  }

  return {
    STATS,
    SPLIT_STATS,
    DEFAULT_SETS,
    PRESETS,
    WEAPON_MAIN_IDS,
    ARMOR_MAIN_IDS,
    SUB_IDS,
    clone,
    statList,
    defaultSets,
    attackKind,
    normalizeStat,
    mergeSets,
  };
});
