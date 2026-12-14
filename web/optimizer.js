/* Pick a loadout that meets "at least" goals, then pushes the other stats up.
   "At least" goals are met from top to bottom. Every "as high as possible"
   stat is added into one total, and that total is what the search maximizes.
   A 4-piece set bonus replaces that set's 2-piece bonus. Accessories add
   their stats and do not count toward a set. The same piece is equipped once. */
(function (root, factory) {
  const gear = typeof module !== "undefined" && module.exports && typeof window === "undefined"
    ? require("./gear.js")
    : root.GearRules;
  const api = factory(gear);
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.GearSearch = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (gear) {
  function optimize(pieces, targets, options, sets) {
    const found = optimizeOne(pieces, targets, options, sets);
    if (!options || !options.two_combinations || !found.loadouts.length) return found;
    const used = found.loadouts[0].pieces;
    const remaining = pieces.filter((piece) => !usedIn(piece, used));
    const held = (options.locked_ids || []).filter((item) => remaining.some((piece) => piece.id === item));
    const second = optimizeOne(remaining, targets, { ...options, locked_ids: held, two_combinations: false }, sets);
    const loadouts = found.loadouts.slice(0, 1);
    if (second.loadouts.length) loadouts.push(second.loadouts[0]);
    return {
      search: found.search,
      considered: found.considered + second.considered,
      loadouts,
      two_combinations: true,
    };
  }

  function optimizeOne(pieces, targets, options, sets) {
    const weaponSlots = num(options && options.weapon_slots, 2);
    const armorSlots = num(options && options.armor_slots, 2);
    const accessorySlots = num(options && options.accessory_slots, 0);
    const attackType = (options && options.attack_type) || "any";
    const lockedIds = (options && options.locked_ids) || [];
    const setIds = (options && options.set_ids) || [];
    if (weaponSlots < 0 || armorSlots < 0 || accessorySlots < 0) {
      throw new Error("slot counts cannot be negative");
    }
    if (weaponSlots + armorSlots + accessorySlots === 0) throw new Error("choose at least one slot");
    targets = (targets || []).filter((target) => target && target.stat);
    if (!targets.length) throw new Error("add at least one stat priority");
    const baseline = {};
    for (const [key, value] of Object.entries((options && options.baseline) || {})) {
      if (isNumber(value)) baseline[key] = Number(value);
    }
    const locked = new Set(lockedIds);
    const usable = pieces.filter((piece) => !locked.has(piece.id) && allowed(piece, attackType));
    const forced = pieces.filter((piece) => locked.has(piece.id));
    const forcedIds = new Set(forced.map((piece) => piece.id));
    for (const id of locked) {
      if (!forcedIds.has(id)) throw new Error("a locked piece is not in the inventory");
    }
    const pools = {
      weapon: usable.filter((piece) => piece.slot === "weapon"),
      armor: usable.filter((piece) => piece.slot === "armor"),
      accessory: usable.filter((piece) => piece.slot === "accessory"),
    };
    const forcedBy = {
      weapon: forced.filter((piece) => piece.slot === "weapon"),
      armor: forced.filter((piece) => piece.slot === "armor"),
      accessory: forced.filter((piece) => piece.slot === "accessory"),
    };
    const counts = { weapon: weaponSlots, armor: armorSlots, accessory: accessorySlots };
    for (const slot of ["weapon", "armor", "accessory"]) {
      if (forcedBy[slot].length > counts[slot]) throw new Error(`more locked ${slot}s than slots`);
    }
    const plan = {
      weapon: Math.max(0, weaponSlots - forcedBy.weapon.length),
      armor: Math.max(0, armorSlots - forcedBy.armor.length),
      accessory: Math.max(0, accessorySlots - forcedBy.accessory.length),
    };
    const wanted = setIds.filter(Boolean).slice(0, 2);
    let search = "exact";
    let exhausted = true;
    for (let pass = 0; pass < 6; pass += 1) {
      if (fits(pools, plan)) {
        exhausted = false;
        break;
      }
      pools.weapon = shortlist(pools.weapon, targets, plan.weapon, wanted);
      pools.armor = shortlist(pools.armor, targets, plan.armor, wanted);
      pools.accessory = shortlist(pools.accessory, targets, plan.accessory, wanted);
      search = "shortlist";
    }
    if (exhausted && search === "shortlist") {
      search = "capped";
      for (const slot of ["weapon", "armor", "accessory"]) {
        pools[slot] = shortlist(pools[slot], targets, plan[slot], wanted).slice(0, Math.max(8, plan[slot] * 3));
      }
    }
    let considered = 0;
    const ranked = [];
    const groups = ["weapon", "armor", "accessory"].map((slot) => combos(pools[slot], plan[slot]));
    forEachProduct(groups, (picked) => {
      const chosen = picked[0].concat(picked[1], picked[2], forced);
      considered += 1;
      if (reusesEquipment(chosen) || !matchesSets(chosen, wanted)) return;
      const totals = gearTotals(chosen, sets);
      const combined = {};
      for (const stat of new Set([...Object.keys(totals), ...Object.keys(baseline)])) {
        combined[stat] = (totals[stat] || 0) + (baseline[stat] || 0);
      }
      ranked.push({ rank: rank(combined, targets), key: chosen.map((piece) => piece.id).join("\0"), chosen, totals, combined });
    });
    ranked.sort((left, right) => compareTuple(right.rank, left.rank));
    const unique = [];
    const seen = new Set();
    for (const item of ranked) {
      if (seen.has(item.key)) continue;
      seen.add(item.key);
      unique.push(describe(item.chosen, item.totals, item.combined, targets, sets));
      if (unique.length === 5) break;
    }
    return { search, considered, loadouts: unique };
  }

  function usedIn(piece, used) {
    return used.some((other) => piece.id === other.id || gear.sameEquipment(piece, other));
  }

  function reusesEquipment(pieces) {
    for (let index = 0; index < pieces.length; index += 1) {
      for (let other = index + 1; other < pieces.length; other += 1) {
        if (gear.sameEquipment(pieces[index], pieces[other])) return true;
      }
    }
    return false;
  }

  function allowed(piece, attackType) {
    if (piece.slot !== "weapon" || attackType === "" || attackType === "any") return true;
    const kind = piece.attack_type || "";
    return kind === "" || kind === attackType;
  }

  function fits(pools, plan) {
    let total = 1;
    for (const slot of Object.keys(plan)) {
      total *= comboCount(pools[slot].length, plan[slot]);
      if (total > 400000) return false;
    }
    return true;
  }

  function comboCount(population, slots) {
    if (slots === 0) return 1;
    if (population < slots) return 0;
    let value = 1;
    for (let index = 0; index < slots; index += 1) value = (value * (population - index)) / (index + 1);
    return value;
  }

  function combos(pieces, slots) {
    if (slots === 0) return [[]];
    if (pieces.length < slots) return [];
    const out = [];
    const path = [];
    function walk(start) {
      if (path.length === slots) {
        out.push(path.slice());
        return;
      }
      for (let index = start; index < pieces.length; index += 1) {
        path.push(pieces[index]);
        walk(index + 1);
        path.pop();
      }
    }
    walk(0);
    return out;
  }

  function forEachProduct(groups, visit) {
    if (groups.some((group) => group.length === 0)) return;
    const picks = new Array(groups.length);
    function walk(depth) {
      if (depth === groups.length) {
        visit(picks);
        return;
      }
      for (const item of groups[depth]) {
        picks[depth] = item;
        walk(depth + 1);
      }
    }
    walk(0);
  }

  function matchesSets(pieces, wanted) {
    if (!wanted.length) return true;
    const counts = countSets(pieces);
    if (wanted.length === 1) return (counts[wanted[0]] || 0) >= 2;
    if (wanted[0] === wanted[1]) return (counts[wanted[0]] || 0) >= 4;
    return (counts[wanted[0]] || 0) >= 2 && (counts[wanted[1]] || 0) >= 2;
  }

  function countSets(pieces) {
    const counts = {};
    for (const piece of pieces) {
      if (piece.slot === "accessory" || !piece.set_id) continue;
      counts[piece.set_id] = (counts[piece.set_id] || 0) + 1;
    }
    return counts;
  }

  function shortlist(pieces, targets, slots, wanted) {
    if (slots <= 0 || pieces.length <= Math.max(8, slots * 4)) return pieces;
    const weights = {};
    targets.forEach((target, index) => {
      weights[target.stat] = 1000 ** (targets.length - index);
    });
    function score(piece) {
      return (piece.lines || []).reduce((sum, line) => sum + line.value * (weights[line.stat || ""] || 0), 0);
    }
    const bySet = {};
    for (const piece of pieces) {
      const key = piece.set_id || "";
      if (!bySet[key]) bySet[key] = [];
      bySet[key].push(piece);
    }
    const kept = {};
    const perSet = Math.max(slots + 2, 4);
    for (const group of Object.values(bySet)) {
      for (const piece of group.slice().sort((a, b) => score(b) - score(a)).slice(0, perSet)) kept[piece.id] = piece;
      for (const target of targets) {
        const ordered = group.slice().sort((a, b) => statOf(b, target.stat) - statOf(a, target.stat));
        for (const piece of ordered.slice(0, 2)) {
          if (statOf(piece, target.stat) > 0) kept[piece.id] = piece;
        }
      }
    }
    const uniqueWanted = [];
    for (const setId of wanted || []) if (!uniqueWanted.includes(setId)) uniqueWanted.push(setId);
    for (const setId of uniqueWanted) {
      const group = pieces.filter((piece) => piece.set_id === setId);
      const need = (wanted || []).filter((item) => item === setId).length >= 2 ? 4 : 2;
      for (const piece of group.slice().sort((a, b) => score(b) - score(a)).slice(0, Math.max(need + 2, perSet))) {
        kept[piece.id] = piece;
      }
    }
    return Object.values(kept);
  }

  function statOf(piece, stat) {
    return (piece.lines || []).reduce((sum, line) => (line.stat === stat ? sum + line.value : sum), 0);
  }

  function gearTotals(pieces, sets) {
    const totals = {};
    const counts = countSets(pieces);
    for (const piece of pieces) {
      for (const line of piece.lines || []) {
        if (!line.stat) continue;
        totals[line.stat] = (totals[line.stat] || 0) + Number(line.value);
      }
    }
    for (const [stat, value] of Object.entries(setBonus(counts, sets))) {
      totals[stat] = (totals[stat] || 0) + value;
    }
    return totals;
  }

  function setBonus(counts, sets) {
    const bonus = {};
    for (const [setId, count] of Object.entries(counts)) {
      const spec = sets[setId];
      if (!spec || count < 2) continue;
      const block = count >= 4 ? spec.four : spec.two;
      for (const [stat, value] of Object.entries(block)) bonus[stat] = (bonus[stat] || 0) + Number(value);
    }
    return bonus;
  }

  function rank(combined, targets) {
    const flags = [];
    const gaps = [];
    let high = 0;
    const order = [];
    for (const target of targets) {
      const value = Number(combined[target.stat] || 0);
      const minimum = Number(target.minimum || 0);
      const met = value + 1e-6 >= minimum;
      flags.push(met ? 1 : 0);
      gaps.push(met ? 0 : value - minimum);
      if (target.mode === "maximize") high += value;
      order.push(value);
    }
    return [flags, gaps, high, order];
  }

  function compareTuple(left, right) {
    const length = Math.max(left.length, right.length);
    for (let index = 0; index < length; index += 1) {
      const a = left[index];
      const b = right[index];
      if (Array.isArray(a) || Array.isArray(b)) {
        const nested = compareTuple(a || [], b || []);
        if (nested) return nested;
      } else if (a < b) return -1;
      else if (a > b) return 1;
    }
    return 0;
  }

  function describe(pieces, totals, combined, targets, sets) {
    const counts = countSets(pieces);
    const active = [];
    for (const setId of Object.keys(counts).sort()) {
      const count = counts[setId];
      if (count < 2 || !sets[setId]) continue;
      const tier = count >= 4 ? 4 : 2;
      active.push({
        set_id: setId,
        name: sets[setId].name,
        count,
        tier,
        bonus: tier === 4 ? sets[setId].four : sets[setId].two,
      });
    }
    const report = targets.map((target) => {
      const value = Number(combined[target.stat] || 0);
      const minimum = Number(target.minimum || 0);
      return {
        stat: target.stat,
        mode: target.mode || "minimum",
        minimum,
        value: round2(value),
        met: value + 1e-6 >= minimum,
        gap: round2(value - minimum),
      };
    });
    const roundedTotals = {};
    for (const key of Object.keys(totals).sort()) roundedTotals[key] = round2(totals[key]);
    const roundedCombined = {};
    for (const key of Object.keys(combined).sort()) {
      if (combined[key]) roundedCombined[key] = round2(combined[key]);
    }
    return { pieces, totals: roundedTotals, combined: roundedCombined, sets: active, targets: report };
  }

  function round2(value) {
    return Math.round(value * 100) / 100;
  }

  function num(value, fallback) {
    return value == null || value === "" ? fallback : Number(value);
  }

  function isNumber(value) {
    if (value == null || value === "") return false;
    return Number.isFinite(Number(value));
  }

  return { optimize, setBonus };
});
