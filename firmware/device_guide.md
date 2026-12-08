# Charm

Pocket-sized square AMOLED Muse companion (`charm-amoled-s3`) with a 1.78"
368x448 touchscreen, 5 MP rear camera, swipe pattern + 4-digit PIN + paired BLE
proximity unlock, hardware privacy slider, 32 GB eMMC spool, Wi-Fi primary
radio, and LTE Cat-1 bis (`EG800Q-NA` + `Nano-SIM`) cellular fallback.

## What it can do

- Hold `TALK` (`SW1`) to record a voice note for Muse; replies appear on the
  368x448 AMOLED display and play on the speaker when enabled.
- Press `SNAP` (`SW2`) to capture a 5 MP (`2592x1944`) JPEG (`<= 1 MiB`) photo
  note via `OV5640-FF` DVP (with `OV2640` fallback), or respond to
  `camera.capture` when explicitly requested.
- Automatically fails over from Wi-Fi to LTE Cat-1 bis (`EG800Q-NA` PPPoS)
  after 2 min offline, and returns to Wi-Fi-only (modem powered off) after
  5 min stable Wi-Fi.
- `charm.status`, `charm.gnss_status`, `charm.auth_lock`, `charm.locate`, `charm.wipe`, and `charm.photo_note` expose
  hardware telemetry, standalone `AT6558R-5N32` GPS/GNSS fix status, immediate lock, and PIN-gated remote wipe.
- `device.health` reports battery voltage/SoC and charging state.

## Controls

- `SW1` (`TALK`, edge): Hold to speak; tap to wake or confirm BLE pairing.
- `SW2` (`SNAP`, edge): Capture still photo / attach photo note.
- `SW3` (`PRIVACY`, 3-pos slider): `LOCK` (hardware mic off + device locked),
  `LIVE` (mic powered + normal use), `MIC-OFF` (hardware mic off, touch/camera active).
- `SW4` (`POWER`, edge): Short press wakes/sleeps; long press toggles power.
- 3x3 swipe pattern or 4-digit touch PIN unlocks the device; a bonded BLE phone
  nearby (`>= -72 dBm`) auto-unlocks unless `SW3` is in `LOCK`.

## Limits

- Live video streaming and the L3 LAN tunnel are disabled to stay within
  cellular and battery envelopes.
- When `SW3` is in `MIC-OFF` or `LOCK`, microphone power is physically cut in
  hardware (`Q1`).
- Offline voice and photo notes spool to soldered 32 GB eMMC (`/sdcard`) and
  upload on reconnect.
