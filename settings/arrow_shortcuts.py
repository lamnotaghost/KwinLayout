"""Move Meta+arrow shortcuts, preserving other shortcuts on both actions."""
import json
import sys
import time
from pathlib import Path

import dbus
from PyQt6.QtGui import QKeySequence

ACTIONS = {
    "Up": ("TopOrMaximize", "Top"),
    "Left": ("Left", "Left"),
    "Right": ("Right", "Right"),
    "Down": ("Bottom", "Bottom"),
}


def shortcuts(accel, action):
    return [list(sequence) for sequence, in accel.shortcutKeys(action) if sequence[0]]


def assign(accel, action, keys):
    if shortcuts(accel, action) == keys:
        return
    accel.setForeignShortcutKeys(action, dbus.Array([(k,) for k in keys], signature="(ai)"))
    if shortcuts(accel, action) != keys:
        raise RuntimeError(f"Не удалось изменить сочетания для {action[1]}")


def move(accel, key, source, destination, index=0):
    if source[:2] == destination[:2]:
        return
    if source:
        original = shortcuts(accel, source)
        assign(accel, source, [k for k in original if k != key])
    try:
        if destination:
            keys = shortcuts(accel, destination)
            keys.insert(index, key)
            assign(accel, destination, keys)
    except Exception:
        if source:
            assign(accel, source, original)
        raise


def main(mode, prefix):
    obj = dbus.SessionBus().get_object("org.kde.kglobalaccel", "/kglobalaccel")
    accel = dbus.Interface(obj, "org.kde.KGlobalAccel")
    if mode == "install":
        for _ in range(50):
            actions = {a[1]: list(a) for a in accel.allActionsForComponent(["kwin", "", "", ""])}
            if all("WindowLayoutsTile" + name in actions for name, _ in ACTIONS.values()):
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("KWin не зарегистрировал действия для Meta+стрелок")

    for direction, (name, native) in ACTIONS.items():
        state = Path(f"{prefix}-{direction.lower()}.json")
        target = ["kwin", "WindowLayoutsTile" + name]
        key = [QKeySequence("Meta+" + direction)[0].toCombined(), 0, 0, 0]
        owner = list(accel.action(key[0]))
        if mode == "install":
            if not state.exists():
                previous = owner
                if owner[:2] == target:
                    previous = actions.get("Window Quick Tile " + native, [])
                keys = shortcuts(accel, previous) if previous else []
                index = keys.index(key) if key in keys else 0
                state.parent.mkdir(parents=True, exist_ok=True)
                temp = state.with_suffix(".tmp")
                temp.write_text(json.dumps([previous, index]))
                temp.replace(state)
            move(accel, key, owner, actions[target[1]])
        elif mode == "restore" and state.exists():
            previous, index = json.loads(state.read_text())
            # Respect a later reassignment to another application.
            if not owner or owner[:2] == target:
                move(accel, key, owner, previous, index)
            state.unlink()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
