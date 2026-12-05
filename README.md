# charm

A flat, standalone Muse client device — a cloud thin client you can hold:
talk to Muse, read replies, snap a photo, from a ~6 mm slab that lives
in a pocket for days.

## Status

Design converged Dec 5, 2026 (v15). Architecture frozen; schematic capture
is the next step. Not yet fabricated.

## The device

- **≈ 59 × 99 × 6 mm**, portrait, ~75–85 g
- **One milled board is the whole plane (~3.4 mm).** Every part sits in a
  pocket milled into the board, tops ~flush; the battery is a sheet cell of
  the same 3.4 mm in its own milled bay; a full-face e-ink laminate covers
  the top.
- **Display:** GoodDisplay GDEY037T03-FT21 — 3.7″ e-paper, 416×240,
  factory-integrated capacitive touch (FT6336U) + 9-LED front light.
- **Brain:** ESP32-S3-WROOM-1-N8R8 (cloud client; Muse runs server-side).
- **Radios:** Wi-Fi primary; SIMCom SIM7080G LTE-M + eSIM as fallback —
  cellular is hard-off while Wi-Fi is associated (radio policy, see notes).
- **Camera:** rear only, sensor on the board's back face, lens in a board
  cutout.
- **Controls:** edge TALK (hold-to-speak) and SNAP buttons, a 3-position
  slider (lock / live / mic-off — the mic-off position cuts mic power in
  hardware), long-press power. 4-digit PIN lock.
- **Battery:** ~900 mAh sheet cell; USB-C (bottom edge, mid-mount in a
  board notch) for charging + data.
- **Audio:** onboard MEMS mic + 15×11 mm speaker (no Bluetooth audio —
  ESP32-S3 has no A2DP; see design notes).

## Repo layout

- `docs/design-notes.md` — the decision log (v1 → v15), with the reasoning
  and the alternatives that were explored and closed.
- `docs/board-spec.md` — the buildable spec: chip selections, GPIO map,
  power tree, mechanical envelope, milling dimensions. **This is what the
  KiCad design starts from.**
- `hardware/` — KiCad project (schematics, layout) — *to come*
- `hardware/bom.csv` — bill of materials — *to come*
- `firmware/` — ESP-IDF firmware — *to come*

## Production plan

1. Schematic + layout in KiCad from `docs/board-spec.md`.
2. Design package: Gerbers/ODB++, BOM, pick-and-place file, assembly
   drawings — committed here.
3. **PCBWay turnkey quote**: PCB fabrication + component sourcing +
   assembly + CNC carrier frame/case, everything they can do in-house.
   Where a specified part isn't in their standard stock, substitutions are
   acceptable **only after review** — every proposed swap gets reported
   before the quote is approved.
4. Hand assembly target after PCBA: plug in panel FPCs + battery, drop
   board into frame, four screws (~2 minutes, no soldering).
