/* Pick a loadout that meets "at least" goals, then pushes the other stats up.
   "At least" goals are met from top to bottom. Every "as high as possible"
   stat is added into one total, and that total is what the search maximizes.
   Pieces with the goal stats are used first. If those cannot fill the slots,
   pieces without those stats are included. When a set effect is chosen,
   only weapons and armor of those sets are used. A 4-piece set bonus replaces
   that set's 2-piece bonus. Accessories add their stats and do not count
   toward a set. The same piece is equipped once. */
(function (root, factory) {
  const gear = typeof module !== "undefined" && module.exports && typeof window === "undefined"
    ? require("./gear.js")
    : root.GearRules;
  const api = factory(gear);
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.GearSearch = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (gear) {
  const BUDGET = 400000;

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
    const wanted = setIds.filter(Boolean).slice(0, 2);
    const wantedIds = new Set(wanted);
    const statIds = [];
    for (const target of targets) if (!statIds.includes(target.stat)) statIds.push(target.stat);
    const statIndex = new Map(statIds.map((stat, index) => [stat, index]));
    const width = statIds.length;
    const vectors = new Map();
    const keyOf = new Map();
    for (const piece of pieces) {
      vectors.set(piece, vectorOf(piece, statIds, statIndex));
      keyOf.set(piece, gear.equipmentKey(piece) || "");
    }

    const locked = new Set(lockedIds);
    const usable = pieces.filter((piece) => !locked.has(piece.id) && allowed(piece, attackType));
    const forced = pieces.filter((piece) => locked.has(piece.id));
    const forcedIds = new Set(forced.map((piece) => piece.id));
    for (const id of locked) {
      if (!forcedIds.has(id)) throw new Error("a locked piece is not in the inventory");
    }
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
    const blockedKeys = new Set();
    for (const piece of forced) {
      const key = keyOf.get(piece);
      if (key) blockedKeys.add(key);
    }
    const pools = {
      weapon: preparePool(usable.filter((piece) => piece.slot === "weapon"), "weapon"),
      armor: preparePool(usable.filter((piece) => piece.slot === "armor"), "armor"),
      accessory: preparePool(usable.filter((piece) => piece.slot === "accessory"), "accessory"),
    };
    const setSlots = plan.weapon + plan.armor + forcedBy.weapon.length + forcedBy.armor.length;
    if (wantedImpossible(wanted, setSlots, forced)) {
      return { search: "exact", considered: 0, loadouts: [] };
    }
    relaxPools(pools, plan);

    const fixed = fixedBonus(wanted, pools, forced, setSlots, sets);
    const base = new Float64Array(width);
    for (const piece of forced) addInto(base, vectors.get(piece));
    for (const [stat, value] of Object.entries(baseline)) {
      const index = statIndex.get(stat);
      if (index !== undefined) base[index] += value;
    }
    if (fixed) addBonus(base, fixed, statIds);
    const loose = new Float64Array(width);
    if (!fixed) {
      for (const spec of Object.values(sets || {})) {
        for (let index = 0; index < width; index += 1) {
          const stat = statIds[index];
          const two = spec.two && spec.two[stat] ? Number(spec.two[stat]) : 0;
          const four = spec.four && spec.four[stat] ? Number(spec.four[stat]) : 0;
          loose[index] += Math.max(two, four, 0);
        }
      }
    }

    const search = reducePools(pools, plan);
    const found = searchPools();
    const loadouts = found.best.map((item) => {
      const totals = gearTotals(item.pieces, sets);
      const combined = {};
      for (const stat of new Set([...Object.keys(totals), ...Object.keys(baseline)])) {
        combined[stat] = (totals[stat] || 0) + (baseline[stat] || 0);
      }
      return describe(item.pieces, totals, combined, targets, sets);
    });
    return { search, considered: found.considered, loadouts };

    function preparePool(list, slot) {
      const next = slot !== "accessory" && wantedIds.size ? list.filter((piece) => wantedIds.has(piece.set_id)) : list;
      return dedupe(next);
    }

    function goalCount(piece) {
      const vec = vectors.get(piece);
      let count = 0;
      for (let index = 0; index < width; index += 1) if (vec[index] > 0) count += 1;
      return count;
    }

    function relaxPools(source, slotPlan) {
      const slots = ["weapon", "armor", "accessory"];
      const withStats = {};
      for (const slot of slots) withStats[slot] = source[slot].filter((piece) => goalCount(piece) > 0);
      for (const slot of slots) {
        if (!slotPlan[slot] || withStats[slot].length >= slotPlan[slot]) {
          source[slot] = withStats[slot];
          continue;
        }
        const fillers = source[slot].filter((piece) => goalCount(piece) === 0);
        source[slot] = withStats[slot].concat(fillers);
      }
    }

    function dedupe(list) {
      const seen = new Map();
      const out = [];
      for (const piece of list) {
        const key = keyOf.get(piece);
        if (key && blockedKeys.has(key)) continue;
        if (!key) {
          out.push(piece);
          continue;
        }
        const previous = seen.get(key);
        if (!previous) {
          seen.set(key, piece);
          out.push(piece);
          continue;
        }
        if (betterVector(vectors.get(piece), vectors.get(previous))) {
          const at = out.indexOf(previous);
          if (at >= 0) out[at] = piece;
          seen.set(key, piece);
        }
      }
      return out;
    }

    function reducePools(source, slotPlan) {
      if (productOf(source, slotPlan) <= BUDGET) return "exact";
      for (const slot of ["weapon", "armor", "accessory"]) {
        if (!slotPlan[slot]) continue;
        source[slot] = bestByStat(source[slot], slotPlan[slot]);
      }
      if (productOf(source, slotPlan) <= BUDGET) return "shortlist";
      const limit = fitLimit(slotPlan);
      for (const slot of ["weapon", "armor", "accessory"]) {
        if (!slotPlan[slot]) continue;
        source[slot] = capList(source[slot], Math.max(limit, slotPlan[slot]), slotPlan[slot]);
      }
      if (productOf(source, slotPlan) > BUDGET) {
        for (const slot of ["weapon", "armor", "accessory"]) {
          if (!slotPlan[slot]) continue;
          source[slot] = source[slot].slice().sort(comparePiece).slice(0, limit);
        }
      }
      return "capped";
    }

    function bestByStat(list, slotsNeeded) {
      const keep = Math.max(slotsNeeded + 2, 4);
      const groups = new Map();
      for (const piece of list) {
        const id = piece.set_id || "";
        if (!groups.has(id)) groups.set(id, []);
        groups.get(id).push(piece);
      }
      const kept = new Set();
      for (const group of groups.values()) {
        for (let index = 0; index < width; index += 1) {
          const ranked = group.filter((piece) => vectors.get(piece)[index] > 0).sort((left, right) => vectors.get(right)[index] - vectors.get(left)[index]);
          for (const piece of ranked.slice(0, keep)) kept.add(piece);
        }
      }
      const next = [...kept];
      return next.length >= slotsNeeded ? next : list;
    }

    function capList(list, limit, slotsNeeded) {
      const reserved = [];
      const reservedIds = new Set();
      for (const setId of wantedIds) {
        const group = list.filter((piece) => piece.set_id === setId).sort(comparePiece);
        for (const piece of group.slice(0, Math.min(group.length, Math.max(slotsNeeded, 1)))) {
          if (reservedIds.has(piece.id)) continue;
          reserved.push(piece);
          reservedIds.add(piece.id);
        }
      }
      const rest = list.filter((piece) => !reservedIds.has(piece.id)).sort(comparePiece);
      return reserved.concat(rest).slice(0, Math.max(limit, reserved.length));
    }

    function comparePiece(left, right) {
      const a = vectors.get(left);
      const b = vectors.get(right);
      for (let index = 0; index < width; index += 1) {
        if (b[index] !== a[index]) return b[index] - a[index];
      }
      return 0;
    }

    function searchPools() {
      const slots = ["weapon", "armor", "accessory"].filter((slot) => plan[slot] > 0);
      for (const slot of slots) {
        pools[slot] = pools[slot].slice().sort(comparePiece);
        if (pools[slot].length < plan[slot]) return { considered: 0, best: [] };
      }
      const groups = slots.map((slot) => pools[slot]);
      const needs = slots.map((slot) => plan[slot]);
      const vecs = groups.map((group) => group.map((piece) => vectors.get(piece)));
      const ceilings = vecs.map((group, index) => buildCeilings(group, needs[index]));
      const running = new Float64Array(width);
      const chosen = [];
      const best = [];
      let considered = 0;

      function walk(slotIndex) {
        if (slotIndex === slots.length) {
          considered += 1;
          const equipped = chosen.concat(forced);
          if (repeats(equipped) || !matchesSets(equipped, wanted)) return;
          pushBest(best, rankOf(running, false), equipped);
          return;
        }
        pick(slotIndex, 0, needs[slotIndex]);
      }

      function pick(slotIndex, start, left) {
        if (left === 0) {
          walk(slotIndex + 1);
          return;
        }
        const pool = groups[slotIndex];
        const rows = vecs[slotIndex];
        for (let index = start; index <= pool.length - left; index += 1) {
          const vec = rows[index];
          if (!hopeful(slotIndex, vec, index + 1, left - 1)) continue;
          chosen.push(pool[index]);
          for (let stat = 0; stat < width; stat += 1) running[stat] += vec[stat];
          pick(slotIndex, index + 1, left - 1);
          chosen.pop();
          for (let stat = 0; stat < width; stat += 1) running[stat] -= vec[stat];
        }
      }

      function hopeful(slotIndex, vec, suffixStart, leftAfter) {
        if (best.length < 5) return true;
        const flags = [];
        const gaps = [];
        let high = 0;
        const order = [];
        for (const target of targets) {
          const index = statIndex.get(target.stat);
          let value = base[index] + running[index] + vec[index];
          if (leftAfter > 0) value += ceilings[slotIndex][index][suffixStart][leftAfter];
          for (let later = slotIndex + 1; later < slots.length; later += 1) {
            value += ceilings[later][index][0][needs[later]];
          }
          if (!fixed) value += loose[index];
          const minimum = Number(target.minimum || 0);
          const met = value + 1e-6 >= minimum;
          flags.push(met ? 1 : 0);
          gaps.push(met ? 0 : value - minimum);
          if (target.mode === "maximize") high += value;
          order.push(value);
        }
        return better(flags.concat(gaps, [high], order), best[best.length - 1].rank);
      }

      function rankOf(sum, useLoose) {
        const flags = [];
        const gaps = [];
        let high = 0;
        const order = [];
        const bonus = useLoose || fixed ? null : setBonus(countSets(chosen.concat(forced)), sets);
        for (const target of targets) {
          const index = statIndex.get(target.stat);
          let value = base[index] + sum[index];
          if (bonus) value += Number(bonus[target.stat] || 0);
          const minimum = Number(target.minimum || 0);
          const met = value + 1e-6 >= minimum;
          flags.push(met ? 1 : 0);
          gaps.push(met ? 0 : value - minimum);
          if (target.mode === "maximize") high += value;
          order.push(value);
        }
        return flags.concat(gaps, [high], order);
      }

      if (!slots.length) {
        considered += 1;
        const equipped = forced.slice();
        if (!repeats(equipped) && matchesSets(equipped, wanted)) pushBest(best, rankOf(running, false), equipped);
      } else walk(0);
      return { considered, best };
    }
  }

  function betterVector(left, right) {
    let higher = false;
    for (let index = 0; index < left.length; index += 1) {
      if (left[index] < right[index]) return false;
      if (left[index] > right[index]) higher = true;
    }
    return higher;
  }

  function wantedImpossible(wanted, setSlots, forced) {
    if (!wanted.length) return false;
    for (const piece of forced) {
      if (piece.slot !== "accessory" && piece.set_id && !wanted.includes(piece.set_id)) return false;
    }
    if (wanted.length === 1) return setSlots < 2;
    return setSlots < 4;
  }

  function fixedBonus(wanted, pools, forced, setSlots, sets) {
    if (!wanted.length) return null;
    const ids = [];
    for (const id of wanted) if (!ids.includes(id)) ids.push(id);
    const equipped = forced.concat(pools.weapon, pools.armor);
    for (const piece of equipped) {
      if (piece.slot === "accessory") continue;
      if (!ids.includes(piece.set_id)) return null;
    }
    if (!setSlots) return null;
    if (ids.length === 1) return setBonus({ [ids[0]]: setSlots }, sets);
    if (ids.length === 2 && setSlots === 4 && wanted[0] !== wanted[1]) {
      return setBonus({ [wanted[0]]: 2, [wanted[1]]: 2 }, sets);
    }
    return null;
  }

  function addBonus(target, bonus, statIds) {
    for (let index = 0; index < statIds.length; index += 1) target[index] += Number(bonus[statIds[index]] || 0);
  }

  function addInto(target, vec) {
    for (let index = 0; index < target.length; index += 1) target[index] += vec[index];
  }

  function vectorOf(piece, statIds, statIndex) {
    const vec = new Float64Array(statIds.length);
    for (const line of piece.lines || []) {
      const index = statIndex.get(line.stat);
      if (index === undefined) continue;
      vec[index] += Number(line.value) || 0;
    }
    return vec;
  }

  function productOf(pools, plan) {
    let total = 1;
    for (const slot of ["weapon", "armor", "accessory"]) {
      total *= comboCount(pools[slot].length, plan[slot]);
      if (total > BUDGET) return total;
    }
    return total;
  }

  function fitLimit(plan) {
    let best = 0;
    for (let size = 1; size <= 40; size += 1) {
      let total = 1;
      let fits = true;
      for (const slot of ["weapon", "armor", "accessory"]) {
        if (!plan[slot]) continue;
        total *= comboCount(size, plan[slot]);
        if (total > BUDGET) {
          fits = false;
          break;
        }
      }
      if (!fits) break;
      best = size;
    }
    return Math.max(best, 1);
  }

  function buildCeilings(vecs, takeMax) {
    const width = vecs[0] ? vecs[0].length : 0;
    const count = vecs.length;
    const tables = [];
    for (let stat = 0; stat < width; stat += 1) {
      const table = new Array(count + 1);
      const sorted = [];
      table[count] = new Float64Array(takeMax + 1);
      for (let start = count - 1; start >= 0; start -= 1) {
        const value = vecs[start][stat];
        let lo = 0;
        let hi = sorted.length;
        while (lo < hi) {
          const mid = (lo + hi) >> 1;
          if (sorted[mid] < value) lo = mid + 1;
          else hi = mid;
        }
        sorted.splice(lo, 0, value);
        const row = new Float64Array(takeMax + 1);
        let sum = 0;
        const have = sorted.length;
        const use = Math.min(takeMax, have);
        for (let take = 1; take <= use; take += 1) {
          sum += sorted[have - take];
          row[take] = sum;
        }
        table[start] = row;
      }
      tables.push(table);
    }
    return tables;
  }

  function pushBest(best, rank, pieces) {
    if (best.length === 5 && !better(rank, best[best.length - 1].rank)) return;
    let at = best.findIndex((item) => better(rank, item.rank));
    if (at < 0) at = best.length;
    best.splice(at, 0, { rank, pieces: pieces.slice() });
    if (best.length > 5) best.pop();
  }

  function better(left, right) {
    const length = Math.max(left.length, right.length);
    for (let index = 0; index < length; index += 1) {
      const delta = (left[index] || 0) - (right[index] || 0);
      if (delta > 1e-6) return true;
      if (delta < -1e-6) return false;
    }
    return false;
  }

  function repeats(list) {
    const ids = new Set();
    const keys = new Set();
    const keyless = [];
    for (const piece of list) {
      if (piece.id && ids.has(piece.id)) return true;
      if (piece.id) ids.add(piece.id);
      const key = gear.equipmentKey(piece);
      if (!key) {
        keyless.push(piece);
        continue;
      }
      if (keys.has(key)) return true;
      keys.add(key);
    }
    for (let index = 0; index < keyless.length; index += 1) {
      for (let other = index + 1; other < keyless.length; other += 1) {
        if (gear.sameEquipment(keyless[index], keyless[other])) return true;
      }
    }
    return false;
  }

  function usedIn(piece, used) {
    return used.some((other) => piece.id === other.id || gear.sameEquipment(piece, other));
  }

  function allowed(piece, attackType) {
    if (piece.slot !== "weapon" || attackType === "" || attackType === "any") return true;
    const kind = piece.attack_type || "";
    return kind === "" || kind === attackType;
  }

  function comboCount(population, slots) {
    if (slots === 0) return 1;
    if (population < slots) return 0;
    let value = 1;
    for (let index = 0; index < slots; index += 1) value = (value * (population - index)) / (index + 1);
    return Math.round(value);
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
