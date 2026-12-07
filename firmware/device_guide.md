# Charm

Pocket-sized e-paper Muse companion (`charm-epd-s3`) with a 3.7" 416x240
monochrome display, capacitive touch, front light, rear camera, capacitive
fingerprint unlock, hardware privacy slider, Wi-Fi primary radio, and LTE Cat-1
bis (or LTE-M) cellular fallback.

## What it can do

- Hold `TALK` (`SW1`) to record a voice note for Muse; replies appear on the
  e-paper display and play on the speaker when enabled.
- Press `SNAP` (`SW2`) to capture a 640x480 JPEG (`<= 150 KB`) photo note via
  `HX6538` SSCMA, or respond to `camera.capture` when explicitly requested.
- Automatically fails over from Wi-Fi to cellular (LTE Cat-1 bis default, or
  `SIM7080G` LTE-M PPPoS) after 2 min offline, and returns to Wi-Fi-only
  (modem powered off) after 5 min stable Wi-Fi.
- `charm.status`, `charm.locate`, `charm.wipe`, and `charm.photo_note` expose
  hardware telemetry, coarse network location, and PIN-gated remote wipe.
- `device.health` reports battery voltage/SoC and charging state.

## Controls

- `SW1` (`TALK`, top edge): Hold to speak; tap to wake or confirm BLE pairing.
- `SW2` (`SNAP`, mid edge): Capture still photo / attach photo note.
- `SW3` (`PRIVACY`, 3-pos slider): `LOCK` (hardware mic off + device locked),
  `LIVE` (mic powered + normal use), `MIC-OFF` (hardware mic off, touch/camera active).
- `SW4` (`POWER`, lower edge): Short press wakes/sleeps; long press toggles power.
- `FP1` (rear fingerprint) or 4-digit touch PIN unlocks the device.

## Limits

- Live video streaming and the L3 LAN tunnel are disabled to stay within
  cellular and battery envelopes.
- When `SW3` is in `MIC-OFF` or `LOCK`, microphone power is physically cut in
  hardware (`Q1`).
- Offline voice and photo notes spool to `/sdcard` and upload on reconnect.
