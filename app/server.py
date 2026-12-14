"""Local site for storing pasted gear screenshots and recommending loadouts."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.catalog import PRESETS, attack_kind, load_sets, save_sets, stat_list
from app.debug_read import describe_image, reread, sample
from app.detect import inventory_frame, nudge_inventory, reset_inventory_frame, set_inventory
from app.outline import box_layout, nudge_slot, reset_slot_offsets
from app.digits import learn_number, relearn_number
from app.icon_match import learn_icon, match_icon, relearn_icon
from app.db import ARTS, ICONS, THUMBS, Store
from app.optimizer import optimize
from app.record import save_confirmed
from app.sets import SET_DIR, learn_set, relearn_set

ROOT = Path(__file__).resolve().parent
store = Store()
app = FastAPI(title="Seven Knights Re:BIRTH Gear Optimizer")


class GearUpdate(BaseModel):
    slot: str | None = None
    set_id: str | None = None
    attack_type: str | None = None
    stars: int | None = None
    enhance: int | None = None
    assigned_to: str | None = None
    lines: list[dict] | None = None


class Target(BaseModel):
    stat: str
    minimum: float = 0
    mode: str = "minimum"


class OptimizeBody(BaseModel):
    targets: list[Target]
    weapon_slots: int = 2
    armor_slots: int = 2
    accessory_slots: int = 0
    attack_type: str = "any"
    baseline: dict[str, float] = Field(default_factory=dict)
    include_assigned: bool = True
    hero: str = ""
    locked_ids: list[str] = Field(default_factory=list)
    set_ids: list[str] = Field(default_factory=list)
    two_combinations: bool = False


class AssignBody(BaseModel):
    hero: str
    ids: list[str]
    replace: bool = True


@app.get("/api/catalog")
def catalog():
    sets = load_sets()
    for set_id in sets:
        sets[set_id]["icon"] = f"/media/sets/{set_id}.png"
    return {"stats": stat_list(), "sets": sets, "presets": PRESETS}


@app.put("/api/sets")
def put_sets(body: dict):
    return load_sets() if not body else save_sets(body)


@app.get("/api/gear")
def gear():
    return {"gear": store.list_gear()}


@app.put("/api/gear/{gear_id}")
def put_gear(gear_id: str, body: GearUpdate):
    updated = store.update_gear(gear_id, body.model_dump(exclude_unset=True))
    if updated is None:
        raise HTTPException(404, "That piece is not in the inventory.")
    return updated


@app.delete("/api/gear/{gear_id}")
def remove_gear(gear_id: str):
    if not store.delete_gear(gear_id):
        raise HTTPException(404, "That piece is not in the inventory.")
    return {"ok": True}


class SlotNudge(BaseModel):
    name: str = ""
    axis: str = ""
    delta: float = 0
    reset: bool = False
    x: float | None = None
    y: float | None = None


@app.get("/api/debug/inventory")
def read_inventory_frame():
    return {"inventory": inventory_frame()}


@app.post("/api/debug/inventory")
def move_inventory_frame(body: SlotNudge):
    try:
        if body.reset:
            reset_inventory_frame()
        elif body.x is not None or body.y is not None:
            set_inventory(body.x, body.y)
        else:
            nudge_inventory(body.axis, body.delta)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    again = reread()
    if again is None:
        return {"inventory": inventory_frame()}
    return again


@app.get("/api/debug/slots")
def debug_slots():
    return {"boxes": box_layout()}


@app.post("/api/debug/slots")
def move_debug_slot(body: SlotNudge):
    try:
        if body.reset:
            reset_slot_offsets()
        else:
            nudge_slot(body.name, body.axis, body.delta)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    again = reread()
    if again is None:
        return {"boxes": box_layout()}
    return again


@app.post("/api/debug/read")
async def debug_read(image: UploadFile = File(...), slot: str = Form("")):
    payload = await image.read()
    array = cv2.imdecode(np.frombuffer(payload, np.uint8), cv2.IMREAD_COLOR)
    if array is None:
        raise HTTPException(400, "That file is not an image.")
    return describe_image(array, slot)


class LearnBody(BaseModel):
    token: str
    kind: str
    value: str
    relearn: bool = False


@app.post("/api/debug/learn")
def debug_learn(body: LearnBody):
    image = sample(body.token)
    if image is None:
        raise HTTPException(400, "That sample expired. Paste the card again.")
    try:
        if body.kind == "stat":
            previous = relearn_icon(image, body.value) if body.relearn else ""
            if not body.relearn:
                learn_icon(image, body.value)
            updated = _apply_learned_stat(body.value, previous if body.relearn else "")
        elif body.kind == "set":
            if body.relearn:
                relearn_set(image, body.value)
            else:
                learn_set(image, body.value)
            updated = 0
        elif body.kind == "number":
            if body.relearn:
                relearn_number(image, body.value)
            else:
                learn_number(image, body.value)
            updated = 0
        else:
            raise HTTPException(400, "Choose a stat, a set, or a number.")
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True, "updated": updated}


def _apply_learned_stat(stat: str, previous: str = "") -> int:
    updated = 0
    kind = attack_kind(stat)
    if not ICONS.exists():
        return 0
    for path in ICONS.glob("*.png"):
        icon = cv2.imread(str(path))
        if icon is None or match_icon(icon)[1] != stat:
            continue
        changed = store.relabel_icon(path.stem, stat, previous) if previous else store.fill_icon_if_empty(path.stem, stat)
        if kind:
            changed = store.mark_base_attack(path.stem, kind) or changed
        if changed:
            updated += 1
    return updated


class ConfirmedLine(BaseModel):
    token: str = ""
    place: str = ""
    kind: str = ""
    stat: str = ""
    value: float | None = None
    unit: str = ""
    text: str = ""


class ConfirmedCard(BaseModel):
    index: int
    set_id: str = ""
    attack_type: str = ""
    stars: int = 0
    enhance: int | None = None
    lines: list[ConfirmedLine] = Field(default_factory=list)


class ConfirmAdd(BaseModel):
    slot: str
    cards: list[ConfirmedCard]


@app.post("/api/scan")
def scan(body: ConfirmAdd):
    """Save the cards confirmed on the add page. The screenshot is not read again."""
    try:
        return save_confirmed(store, body.slot, [card.model_dump() for card in body.cards])
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/optimize")
def run_optimize(body: OptimizeBody):
    pieces = []
    for piece in store.list_gear():
        if not body.include_assigned and piece["assigned_to"] and piece["assigned_to"] != body.hero:
            continue
        pieces.append(piece)
    try:
        return optimize(
            pieces,
            [target.model_dump() for target in body.targets],
            weapon_slots=body.weapon_slots,
            armor_slots=body.armor_slots,
            accessory_slots=body.accessory_slots,
            attack_type=body.attack_type,
            baseline=body.baseline,
            locked_ids=body.locked_ids,
            set_ids=body.set_ids,
            two_combinations=body.two_combinations,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/assign")
def assign(body: AssignBody):
    store.assign(body.hero.strip(), body.ids, body.replace)
    return {"ok": True}


@app.get("/media/{kind}/{name}")
def media(kind: str, name: str):
    folders = {"thumbs": THUMBS, "icons": ICONS, "arts": ARTS, "sets": SET_DIR}
    folder = folders.get(kind)
    if folder is None or not name.endswith(".png") or "/" in name or "\\" in name:
        raise HTTPException(404)
    path = folder / name
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path)


app.mount("/", StaticFiles(directory=ROOT / "static", html=True), name="static")
