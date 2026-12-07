# Charm Firmware Architecture (`ESP32-S3-WROOM-1U-N16R8`)

_Derived from `docs/board-spec.md` (v5) and the Step-1 SDK audit (`aux://kn-021975`). Target hardware: `ESP32-S3-WROOM-1U-N16R8` (`16 MB` QSPI flash + `8 MB` octal PSRAM)._

## 1. Upstream SDK & Licensing Baseline

- **Primary SDK:** [`facebookincubator/muse-gadget-sdk`](https://github.com/facebookincubator/muse-gadget-sdk) (pinned at `1ed2f5a`, Apache-2.0, **ESP-IDF `v6.0.3`**).
  - Reused directly: `muse_app` transport/auth/voice/photo-notes state machines, `camera_sscma.c` (`Himax HX6538` WiseEye2 SPI bridge), `partitions_muse.csv` (`16 MB` flash layout), `board_hal.h` abstraction (modeled after `board_reterminal_sticky.c`).
- **Display & Touch SDK:** [`Free-Ink/freeink-sdk`](https://github.com/Free-Ink/freeink-sdk) (`2c047df7`, MIT).
  - Reused directly: `Uc8253MurphyDriver` (`GDEY037T03` `240×416` / `416×240` landscape `1-bpp` LUT + partial refresh), `FT6336U` capacitive touch driver (`0x38`), and `FrontlightManager` (`LEDC` `25 kHz` PWM brightness curve).
- **Licensing obligation:** Retaining Apache-2.0 components requires keeping upstream copyright headers and shipping a top-level `NOTICE` file when `firmware/` code is added.

## 2. Repository & Component Layout (Target `firmware/`)

```text
firmware/
├── CMakeLists.txt
├── sdkconfig.defaults              # ESP32-S3, 16MB QSPI flash, 8MB Octal PSRAM, USB-Serial/JTAG
├── partitions_muse.csv             # 16MB: nvs, otadata, phy_init, ota_0 (4M), ota_1 (4M), apps, files, mg_queue, coredump
└── components/
    ├── board_charm_v5/             # Implements muse-gadget-sdk board_hal.h for Rev A PCB
    │   ├── board_charm_v5.c        # Pin init, SPI2 mutex arbitration, I2C0 init, U15 PCA9535 shadow reg
    │   ├── expander_pca9535.c      # Atomic bitmask R/W + EXP_INT_N (GPIO4) demux
    │   ├── power_policy.c          # Wi-Fi/LTE-M hysteresis, U13/U18/Q5 rails, >=2s R502-A gate
    │   └── privacy_lock.c          # SW3 LOCK/LIVE/MIC-OFF state + FP1 UART2 + PIN fallback
    ├── epd_freeink/                # Wraps Free-Ink Uc8253MurphyDriver + FT6336U + FrontlightManager (GPIO21 -> U14 LMV321IDBVR / J9)
    ├── modem_sim7080g/             # esp_modem PPPoS over UART1 (GPIO17/18/42/45) + U15 PWRKEY/RESET + PSM/eDRX
    └── fp_r502a/                   # Grow R502-A UART2 (GPIO47/GPIO48) match-on-module protocol + sleep/power-gate
```

## 3. Shared Bus & Hardware Arbitration (`board_charm_v5`)

### 3.1 `SPI2_HOST` (`FSPI`) Shared Bus (`GPIO11/12/13`)
Three devices share `SPI2_HOST` under ESP-IDF's built-in `spi_bus_acquire_bus()` / FreeRTOS transaction serialization (each uses its own `spi_device_handle_t` with active-LOW external pull-ups on `CS`):

| Device | CS Pin | Max Clock | Mode | Notes |
|---|---|---|---|---|
| `EPD1` (`UC8253`) | `GPIO10` (`EPD_CS_N`) | `10 MHz` | Write-only (`MISO` ignored) | Checks `GPIO9` (`EPD_BUSY`) before SPI bursts; never blocks ISR |
| `J4` (microSD `SDSPI`) | `GPIO15` (`SD_CS_N`) | `20 MHz` | Full-duplex `SDSPI` | Matches `board_reterminal_sticky.c`; mounts LittleFS/FAT queue |
| `U16` (`HX6538-A` SSCMA) | `GPIO16` (`CAM_CS_N`) | `12 MHz` | Full-duplex `camera_sscma.c` | Powered via `U18` (`U15 P0.2`) only during capture; `CAM_SYNC` on `U15 P1.2` |

### 3.2 `I2C0` (`400 kHz`, `GPIO7/8`) & `U15` (`PCA9535PW`) Interrupt Demux
- Shared `I2C0` hosts `TP1` (`0x38`), `U6` (`0x36`), `U10` (`0x6A`), `U11` (`0x53/0x57`), `U12` (`0x5A`), and `U15` (`0x20`).
- `U15` (`PCA9535PW,118`) aggregates 6 slow inputs (`FP_WAKEUP_N`, `CAM_SYNC`, `SD_CD_N`, `SW3_LOCK_N`, `SW3_MICOFF_N`, `MODEM_RI_N`) onto `GPIO4` (`EXP_INT_N`, active-LOW open-drain).
- **Boot & reset safety:** `U15` output shadow register initializes all power enables (`P0.2 CAM_PWR_EN`, `P0.4 MODEM_EN`, `P0.7 FP_PWR_EN`, `P1.0 AMP_SD_N`) to `0`; external `100 kΩ` pull-downs hold rails OFF before `I2C0` comes up.

## 4. Power, Radio, Fingerprint & Privacy State Machines

### 4.1 Cellular Radio Hysteresis (`modem_sim7080g` + `power_policy.c`)
- **Rule (from `board-spec.md` §11):** `U3` (`SIM7080G`) is **hard-OFF (`U15 P0.4 MODEM_EN = 0`, cutting `U13 TPS22965DSGR`) whenever Wi-Fi is associated**, consuming `0 µA`.
- **Wi-Fi -> LTE-M transition:** Start a `120 s` timer when Wi-Fi disconnects or fails TLS reachability; only on expiry assert `MODEM_EN = 1`, pulse `MODEM_PWRKEY_CTL` (`U15 P0.5` -> `Q3`), wait for `MODEM_STATUS` (`U15 P1.7 = 1`), and attach `esp_modem` PPPoS (`115200` -> `921600` baud with `RTS/CTS` on `GPIO42/45`).
- **LTE-M -> Wi-Fi transition:** When Wi-Fi stays stably associated and reachable for `300 s`, drain `mg_queue`, gracefully `AT+CPOWD=1`, then deassert `MODEM_EN = 0`.
- **Strapping & zero back-power:** `U17` (`TXS0108EPWR`) `OE` is tied to `U3 VDD_EXT` (`1.8 V`), putting all `UART1` pins in Hi-Z while `U3` is OFF; `GPIO45` (`MODEM_CTS`) has an external `10 kΩ` pull-down so `VDD_SPI` always straps to `3.3 V` at boot.

### 4.2 Fingerprint (`fp_r502a`) Power & Back-Power Rules
- Standby: `3.3VT` stays powered (`~2 µA`), `Q5`/`Q6` keep `VCC_3.3V` OFF (`U15 P0.7 = 0`), and `GPIO47` (`FP_TX`) is driven LOW (`0 V`) to prevent back-powering `R502-A` through ESD diodes.
- Wake: Finger touch pulls `WAKEUP_N` LOW -> `U15 P1.1` -> `GPIO4` (`EXP_INT_N`) -> ESP32 wakes -> asserts `FP_PWR_EN = 1` (enforcing `>= 2.0 s` off-time since last power-down per `R502-A` manual) -> configures `UART2` (`57600` baud) -> runs `GenImg`/`Search` match-on-module -> receives match/no-match -> drops `UART2` TX LOW and sets `FP_PWR_EN = 0`.
- Fallback: 4+ digit PIN entry on `TP1` (`FT6336U`) whenever `FP1` fails 5 times or is unavailable.

### 4.3 Privacy & Lock State Machine (`SW3` + `privacy_lock.c`)
- `SW3 = MIC-OFF` (`U15 P1.5 = 0`): hardware P-FET `Q1` physically cuts `MK1` `VDD` (non-overridable); firmware mutes voice-capture UI and shows `[MIC OFF]` badge on `EPD1`.
- `SW3 = LOCK` (`U15 P1.4 = 0`): disables `SW1` (`TALK`) and `SW2` (`SNAP`), clears unlocked session token, and forces `FP1` or PIN unlock on next wake.
- `SW3 = LIVE`: normal operation; auto-locks after `60 s` idle.

### 4.4 Deep-Sleep Wake Matrix
- **Active wake sources (`ext1` / `RTC_GPIO`):** `GPIO1` (`SW1 TALK`), `GPIO2` (`SW2 SNAP`), `GPIO3` (`SW4 POWER`), `GPIO4` (`EXP_INT_N` covering `FP_WAKEUP_N`, `SW3`, `MODEM_RI_N`), `GPIO5` (`IMU_INT1` raise/tap), `GPIO6` (`TP_INT_N` when touch armed).
- **Pre-sleep shutdown:** `FL_PWM = 0` (`GPIO21`), `U15` sets `AMP_SD_N = 0`, `CAM_PWR_EN = 0`, `FP_PWR_EN = 0` (`>= 2 s` timer recorded), `TP_RST_N = 0` (if touch wake disarmed).

## 5. Voice, Camera & Offline Store-and-Forward

- **Voice turn (`SW1`):** Assert `AMP_SD_N = 1` only for TTS playback (`U9 MAX98357A`); capture `16 kHz / 16-bit` mono PCM from `MK1` via `I2S0` (`GPIO38–41`), stream or buffer to `mg_queue` if offline.
- **Photo note (`SW2`):** Assert `U15 P0.2 CAM_PWR_EN = 1`, release `CAM_RST_N`, wait for `HX6538-A` ready, trigger `640×480` JPEG capture (`<= 150 KB`) over `SPI2` (`camera_sscma.c`), immediately power down `U18`, render thumbnail/confirm on `EPD1` (`0.25 s` partial refresh), and upload or persist to `mg_queue` (`SD`/`LittleFS`).

## 6. Flash Security & Bring-Up Verification Strategy

1. **Security:** Enable ESP32-S3 **Secure Boot v2** + **Flash Encryption** at initial device bring-up (never retroactively on field units); store Muse client credentials and PIN hash in encrypted `nvs`.
2. **Host-native CI tests (`cmake` + `gcc`):** Pure-C unit tests (no ESP32 hardware required) covering `power_policy.c` Wi-Fi/LTE-M hysteresis timers, `expander_pca9535.c` shadow register masks, `fp_r502a` `2 s` cooldown invariant, and `privacy_lock.c` state transitions.
3. **Phase 0 dev-kit bench:** Bring up `ESP-IDF v6.0.3` + `ESP32-S3-N16R8` + `GDEY037T03-FT21` (`DESPI-C02`) + `Grove Vision AI V2` (`HX6538`) + `SIM7080G` breakout + `R502-A` before Rev A PCBA fabrication.
