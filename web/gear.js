/* Two records are the same piece when the set, equipment type, main stat,
   and all four substat lines match. Base stats are not part of that check. */
(function (root, factory) {
  const catalog = typeof module !== "undefined" && module.exports && typeof window === "undefined"
    ? require("./catalog.js")
    : root.GearCatalog;
  const api = factory(catalog);
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.GearRules = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (catalog) {
  const SUB_LINES = ["l1", "r1", "l2", "r2"];

  function normalizeStat(kind, stat, unit) {
    return catalog.normalizeStat(kind, stat, unit);
  }

  function hasValue(line) {
    return line && line.value != null && numeric(line.value) != null;
  }

  function numeric(value) {
    const number = Number(value);
    if (!Number.isFinite(number)) return null;
    return Math.round(number * 10000) / 10000;
  }

  function unitOf(line) {
    return line && line.unit === "%" ? "%" : "";
  }

  function mainLine(piece) {
    const lines = (piece.lines || []).filter(hasValue);
    for (const line of lines) if (line.place === "main") return line;
    for (const line of lines) if ((line.kind || "") === "main") return line;
    return null;
  }

  function subLines(piece) {
    const placed = {};
    const ordered = [];
    for (const line of piece.lines || []) {
      if (!hasValue(line)) continue;
      const place = String(line.place || "");
      if (SUB_LINES.includes(place) && !placed[place]) placed[place] = line;
      else if ((line.kind || "") === "sub") ordered.push(line);
    }
    if (Object.keys(placed).length) return SUB_LINES.map((place) => placed[place] || null);
    const rows = ordered.slice(0, 4);
    while (rows.length < 4) rows.push(null);
    return rows;
  }

  function hasComparedStats(piece) {
    if (mainLine(piece)) return true;
    return subLines(piece).some((line) => line != null);
  }

  function lineMatches(left, right) {
    if (left == null || right == null) return left == null && right == null;
    if (unitOf(left) !== unitOf(right)) return false;
    if (numeric(left.value) !== numeric(right.value)) return false;
    const statLeft = normalizeStat(left.kind || "", left.stat || "", unitOf(left));
    const statRight = normalizeStat(right.kind || "", right.stat || "", unitOf(right));
    if (statLeft && statRight) return statLeft === statRight;
    const iconLeft = String(left.icon_id || "").trim();
    const iconRight = String(right.icon_id || "").trim();
    return Boolean(iconLeft && iconRight && iconLeft === iconRight);
  }

  function sameEquipment(left, right) {
    if (left.id && left.id === right.id) return true;
    if (!hasComparedStats(left) || !hasComparedStats(right)) return false;
    if (String(left.set_id || "").trim() !== String(right.set_id || "").trim()) return false;
    if ((left.slot || "") !== (right.slot || "")) return false;
    if (!lineMatches(mainLine(left), mainLine(right))) return false;
    const subs = subLines(left);
    const others = subLines(right);
    return subs.every((line, index) => lineMatches(line, others[index]));
  }

  function lineKey(line) {
    if (!line) return "-";
    const unit = unitOf(line);
    const stat = normalizeStat(line.kind || "", line.stat || "", unit);
    const value = numeric(line.value);
    if (stat) return `${stat}|${unit}|${value}`;
    return `icon|${String(line.icon_id || "").trim()}|${unit}|${value}`;
  }

  function equipmentKey(piece) {
    if (!piece || !hasComparedStats(piece)) return "";
    const subs = subLines(piece).map(lineKey).join("/");
    return [piece.slot || "", String(piece.set_id || "").trim(), lineKey(mainLine(piece)), subs].join("#");
  }

  function cleanLine(line) {
    const value = numeric(line.value);
    if (value == null) return null;
    const kind = line.kind || "sub";
    const unit = line.unit === "%" ? "%" : "";
    return {
      kind,
      place: line.place || "",
      value,
      unit,
      stat: normalizeStat(kind, line.stat || "", unit),
      text: line.text || "",
      icon_id: line.icon_id || "",
    };
  }

  function cleanPiece(input) {
    const slot = input.slot;
    if (slot !== "weapon" && slot !== "armor" && slot !== "accessory") {
      throw new Error("Choose weapons, armor, or accessories.");
    }
    const lines = (input.lines || []).map(cleanLine).filter(Boolean);
    let enhance = input.enhance;
    if (enhance == null || enhance === "") enhance = null;
    else enhance = Number(enhance);
    return {
      id: input.id || "",
      slot,
      set_id: slot === "accessory" ? "" : String(input.set_id || ""),
      attack_type: input.attack_type || "",
      stars: Number(input.stars) || 0,
      enhance: enhance != null && Number.isFinite(enhance) ? enhance : null,
      quantity: Math.max(1, Number(input.quantity) || 1),
      lines,
      assigned_to: input.assigned_to || "",
    };
  }

  return { sameEquipment, equipmentKey, cleanPiece, cleanLine, hasComparedStats };
});
