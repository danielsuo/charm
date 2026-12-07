# Charm Firmware Architecture (`ESP32-S3-WROOM-1-N16R8`)

_Derived from `docs/board-spec.md` (v5) and the Step-1 SDK audit (`aux://kn-021975`). Target hardware: `ESP32-S3-WROOM-1-N16R8` (`16 MB` QSPI flash + `8 MB` octal PSRAM)._

## 1. Upstream SDK, Non-Forking Product Integration & Partition Table

- **Primary SDK:** [`facebookincubator/muse-gadget-sdk`](https://github.com/facebookincubator/muse-gadget-sdk) (pinned at `1ed2f5a`, Apache-2.0, **ESP-IDF `v6.0.3`**).
  - **Real upstream integration contracts (verified against `1ed2f5a`):**
    - `esp32/cmake/project.cmake` (non-forking enclosing-project include; sets `EXTRA_COMPONENT_DIRS` to SDK `main/` + `components/` and accepts `PRODUCT_CONTROL_COMPONENT`, `PRODUCT_CONTROL_EXTENSION_HEADER`, `PRODUCT_CONTROL_EXTENSION_IMPL`).
    - `esp32/components/muse/muse_board.h` (`muse_board_t` contract + `muse_board_get()`, button edges `MUSE_BTN_*`).
    - `esp32/components/muse/eink/muse_eink_board.h` (`muse_eink::BoardRendering` — `begin`, `present`, `invalidate`, `pending`).
    - `esp32/components/muse/board_capabilities.h` (`board_capabilities_init()` + `components/capabilities_registry/` registration for Charm IMU/NFC/haptics/FP1/modem).
    - `esp32/main/voice_board.h` (`VOICE_MIC_RATE 16000`, `VOICE_SPEAKER_RATE 48000`, `voice_board_init()`, `voice_board_mic_*()`).
    - `esp32/components/camera/camera_sscma.h` (`Himax HX6538` WiseEye2 SPI bridge, `.reset = NULL` for power-up reset).
    - `esp32/components/muse/muse_passcode_core.h` (`muse_passcode_core.c` / `muse_passcode_ui.c` 4-digit PIN lock + exponential backoff).
- **Display & Touch SDK:** [`Free-Ink/freeink-sdk`](https://github.com/Free-Ink/freeink-sdk) (`2c047df7`, MIT) — `Uc8253MurphyDriver` (`240×416` / `416×240` landscape `1-bpp`), `FT6336U` (`0x38`), and `FrontlightManager` (`LEDC` `25 kHz`).
- **Flash Partition Table (`partitions_muse.csv` vs `partitions_muse_8mb.csv`):**
  - `N16R8` (`16 MB`) uses upstream `esp32/partitions_muse.csv`: `nvs` (`0xC000`), `otadata` (`0x2000`), `phy_init` (`0x1000`), `ota_0` (`4M`), `ota_1` (`4M`), `prod_data` (`0x1000`), `prod_bak` (`0x1000`), `apps` (`2M` LittleFS), `files` (`4M` LittleFS), **`mg_queue` (`1856 KB` offline BLE/voice clip queue)**.
  - By contrast, `esp32/partitions_muse_8mb.csv` shrinks `ota_0`/`ota_1` to `0x3E0000` (`~3.875 MB`) and **omits `apps`, `files`, and `mg_queue`** — justifying `16 MB` `N16R8` for `esp_modem` PPPoS + FreeInk + offline store-and-forward.
- **Licensing obligation:** Retaining Apache-2.0 components requires keeping upstream copyright headers and shipping a top-level `NOTICE` file when `firmware/` code is added.

## 2. Non-Forking Repository Layout & `board_charm.h` Pin Contract

Per `muse-gadget-sdk/esp32/docs/product-integration.md`, `firmware/` wraps the upstream SDK as a git submodule (zero SDK edits) and passes `PRODUCT_CONTROL_*` before `include(.../esp32/cmake/project.cmake)`:

```cmake
# firmware/CMakeLists.txt (non-forking integration)
cmake_minimum_required(VERSION 3.16)
set(PRODUCT_CONTROL_COMPONENT charm_product_control)
set(PRODUCT_CONTROL_EXTENSION_HEADER product_control_extension.h)
set(PRODUCT_CONTROL_EXTENSION_IMPL product_control_extension.inc)
include(${CMAKE_CURRENT_LIST_DIR}/third_party/muse-gadget-sdk/esp32/cmake/project.cmake)
project(charm)
```

```text
firmware/
├── CMakeLists.txt
├── sdkconfig.defaults              # ESP32-S3, 16MB QSPI flash, 8MB Octal PSRAM, partitions_muse.csv
├── third_party/muse-gadget-sdk/    # Git submodule @ 1ed2f5a (unmodified)
└── components/
    ├── charm_product_control/      # PRODUCT_CONTROL_EXTENSION_HEADER/IMPL for cellular/FP1/privacy hooks
    ├── board_charm_v5/             # Implements muse_board.h, muse_eink_board.h, voice_board.h, board_capabilities.h
    │   ├── include/board_charm.h   # Single source of truth for all GPIO + U15 PCA9535 pin defines
    │   ├── board_charm_v5.c        # Pin init, single SPI2_HOST owner, I2C0 init, U15 shadow reg
    │   ├── expander_pca9535.c      # Atomic bitmask R/W + EXP_INT_N (GPIO4) demux
    │   ├── power_policy.c          # Wi-Fi/LTE-M hysteresis, U8/U13/U14/U18/Q5 rails, >=2s R502-A gate
    │   └── privacy_lock.c          # SW3 LOCK/LIVE/MIC-OFF + FP1 UART2 + muse_passcode_core.c PIN fallback
    ├── epd_freeink/                # Wraps Uc8253MurphyDriver + FT6336U + FrontlightManager (GPIO21 + U15 P0.5 FL_EN)
    ├── modem_sim7080g/             # esp_modem PPPoS over UART1 (TXU0204/TXU0102) + GPIO46 PWRKEY + PSM/eDRX
    └── fp_r502a/                   # Grow R502-A UART2 (GPIO47/48) match-on-module + sleep/power-gate
```

### `board_charm.h` Pin Header Contract

```c
#pragma once
/* Native ESP32-S3-WROOM-1-N16R8 GPIOs */
#define CHARM_GPIO_BOOT_PAD          GPIO_NUM_0
#define CHARM_GPIO_BTN_TALK_N        GPIO_NUM_1   /* RTC wake, ext 10k PU */
#define CHARM_GPIO_BTN_SNAP_N        GPIO_NUM_2   /* RTC wake, ext 10k PU */
#define CHARM_GPIO_BTN_POWER_N       GPIO_NUM_3   /* RTC wake, ext 10k PU (JTAG strap=1) */
#define CHARM_GPIO_EXP_INT_N         GPIO_NUM_4   /* RTC wake, U15 INT#, ext 10k PU */
#define CHARM_GPIO_IMU_INT1          GPIO_NUM_5   /* RTC wake, U10 INT1 */
#define CHARM_GPIO_TP_INT_N          GPIO_NUM_6   /* RTC wake, TP1 INT#, ext 10k PU */
#define CHARM_GPIO_I2C_SDA           GPIO_NUM_7   /* I2C0 400kHz, ext 4.7k PU */
#define CHARM_GPIO_I2C_SCL           GPIO_NUM_8   /* I2C0 400kHz, ext 4.7k PU */
#define CHARM_GPIO_EPD_BUSY          GPIO_NUM_9
#define CHARM_GPIO_EPD_CS_N          GPIO_NUM_10  /* SPI2 CS0, ext 10k PU */
#define CHARM_GPIO_SPI2_MOSI         GPIO_NUM_11
#define CHARM_GPIO_SPI2_SCLK         GPIO_NUM_12
#define CHARM_GPIO_SPI2_MISO         GPIO_NUM_13
#define CHARM_GPIO_EPD_DC            GPIO_NUM_14
#define CHARM_GPIO_SD_CS_N           GPIO_NUM_15  /* SPI2 CS1, ext 10k PU */
#define CHARM_GPIO_CAM_CS_N          GPIO_NUM_16  /* SPI2 CS2, ext 10k PU */
#define CHARM_GPIO_MODEM_TX          GPIO_NUM_17  /* UART1 via U17 TXU0204 */
#define CHARM_GPIO_MODEM_RX          GPIO_NUM_18  /* UART1 via U17 TXU0204 */
#define CHARM_GPIO_FL_PWM            GPIO_NUM_21  /* LEDC 25kHz -> U14 TLV9001S, 100k PD */
#define CHARM_GPIO_I2S_BCLK          GPIO_NUM_38
#define CHARM_GPIO_I2S_WS            GPIO_NUM_39
#define CHARM_GPIO_I2S_DIN           GPIO_NUM_40  /* 10k PD when Q1 cuts MK1 */
#define CHARM_GPIO_I2S_DOUT          GPIO_NUM_41
#define CHARM_GPIO_MODEM_RTS         GPIO_NUM_42  /* UART1 via U17 TXU0204 */
#define CHARM_GPIO_MODEM_CTS         GPIO_NUM_45  /* Strapping VDD_SPI: ext 10k PD */
#define CHARM_GPIO_MODEM_PWRKEY_CTL  GPIO_NUM_46  /* Strapping LOG_MSG: ext 100k PD -> Q3 */
#define CHARM_GPIO_FP_TX             GPIO_NUM_47  /* UART2 TX (drive 0V when FP off) */
#define CHARM_GPIO_FP_RX             GPIO_NUM_48  /* UART2 RX */

/* U15 PCA9535PW (0x20) Expander Bit Masks */
#define CHARM_EXP_EPD_RST_N          (1u << 0)   /* P0.0 Out */
#define CHARM_EXP_TP_RST_N           (1u << 1)   /* P0.1 Out */
#define CHARM_EXP_CAM_PWR_EN         (1u << 2)   /* P0.2 Out (U18/U20/U21, 100k PD) */
#define CHARM_EXP_CHG_STAT_N         (1u << 3)   /* P0.3 In  (U5 CHG#, 100k PU) */
#define CHARM_EXP_MODEM_EN           (1u << 4)   /* P0.4 Out (U8 EN + U13 ON, 100k PD) */
#define CHARM_EXP_FL_EN              (1u << 5)   /* P0.5 Out (U14 SHDN#, 100k PD) */
#define CHARM_EXP_MODEM_RST_CTL      (1u << 6)   /* P0.6 Out (Q4 gate, 100k PD) */
#define CHARM_EXP_FP_PWR_EN          (1u << 7)   /* P0.7 Out (Q6->Q5, 100k PD) */
#define CHARM_EXP_AMP_SD_N           (1u << 8)   /* P1.0 Out (U9 SD_MODE#, 100k PD) */
#define CHARM_EXP_FP_WAKEUP_N        (1u << 9)   /* P1.1 In  (J7 WAKEUP, 100k PU) */
#define CHARM_EXP_CAM_SYNC           (1u << 10)  /* P1.2 In  (U16 GPIO_INT) */
#define CHARM_EXP_SD_CD_N            (1u << 11)  /* P1.3 In  (J4 SD_CD, 100k PU) */
#define CHARM_EXP_SW3_LOCK_N         (1u << 12)  /* P1.4 In  (SW3 Pos1, 100k PU) */
#define CHARM_EXP_SW3_MICOFF_N       (1u << 13)  /* P1.5 In  (SW3 Pos3, 100k PU) */
#define CHARM_EXP_MODEM_RI_N         (1u << 14)  /* P1.6 In  (via U23 TXU0102) */
#define CHARM_EXP_MODEM_STATUS       (1u << 15)  /* P1.7 In  (via U23 TXU0102) */
```

## 3. Shared Bus & Hardware Arbitration (`board_charm_v5`)

### 3.1 `SPI2_HOST` (`FSPI`) Shared Bus (`GPIO11/12/13`)
`board_charm_v5.c` is the **sole initializer of `SPI2_HOST`** (`spi_bus_initialize()`), honoring `camera_sscma.h`'s rule that `host` may be shared only with idle devices under FreeRTOS `spi_bus_acquire_bus()` serialization:

| Device | CS Pin | Max Clock | Mode | Notes |
|---|---|---|---|---|
| `EPD1` (`UC8253`) | `GPIO10` (`EPD_CS_N`) | `10 MHz` | Write-only (`MISO` ignored) | Checks `GPIO9` (`EPD_BUSY`) before SPI bursts; idle between refreshes |
| `J4` (microSD `SDSPI`) | `GPIO15` (`SD_CS_N`) | `20 MHz` | Full-duplex `SDSPI` | Matches `board_reterminal_sticky.c`; mounts FAT VFS (`/sdcard`, separate from flash `mg_queue` partition) |
| `U16` (`HX6538-A` SSCMA) | `GPIO16` (`CAM_CS_N`) | `12 MHz` | Full-duplex `camera_sscma.c` | Powered via `U18`/`U20`/`U21` (`U15 P0.2`) only during capture; `.reset = NULL` (RC POR); `CAM_SYNC` on `U15 P1.2` |

### 3.2 `I2C0` (`400 kHz`, `GPIO7/8`) & `U15` (`PCA9535PW`) Interrupt Demux
- Shared `I2C0` hosts `TP1` (`0x38`), `U6` (`0x36`), `U10` (`0x6A`), `U11` (`0x53/0x57`), `U12` (`0x5A`), and `U15` (`0x20`).
- `U15` (`PCA9535PW,118`, true Hi-Z POR) aggregates 6 slow inputs (`CHG_STAT_N`, `FP_WAKEUP_N`, `SW3_LOCK_N`, `SW3_MICOFF_N`, `MODEM_RI_N`, `SD_CD_N`) onto `GPIO4` (`EXP_INT_N`, active-LOW open-drain).
- **Boot & reset safety:** `U15` output shadow register initializes all enables (`P0.2 CAM_PWR_EN`, `P0.4 MODEM_EN`, `P0.5 FL_EN`, `P0.7 FP_PWR_EN`, `P1.0 AMP_SD_N`) to `0`; external `100 kΩ` pull-downs hold rails OFF before `I2C0` initializes.

## 4. Power, Radio, Fingerprint & Privacy State Machines

### 4.1 Cellular Radio Hysteresis (`modem_sim7080g` + `power_policy.c`)
- **Rule (`board-spec.md` §11):** `U8` (`3.8 V` buck-boost) + `U13` (`TPS22965DSGR`) + `U3` (`SIM7080G`) are **hard-OFF (`U15 P0.4 MODEM_EN = 0`) whenever Wi-Fi is associated**, drawing `0.1 µA` (`U8` disabled).
- **Wi-Fi -> LTE-M transition:** Start a `120 s` timer when Wi-Fi disconnects or fails TLS reachability; on expiry assert `MODEM_EN = 1` (brings up `U8` + soft-starts `U13` into `CBULK`), pulse `GPIO46` (`MODEM_PWRKEY_CTL` -> `Q3`), wait for `MODEM_STATUS` (`U15 P1.7 = 1`), and attach `esp_modem` PPPoS (`115200` -> `921600` baud with `RTS/CTS` on `GPIO42/45`).
- **LTE-M -> Wi-Fi transition:** When Wi-Fi stays stably associated and reachable for `300 s`, drain `mg_queue` / SD spool, gracefully `AT+CPOWD=1`, then deassert `MODEM_EN = 0`.
- **Strapping & zero back-power:** `U17` (`TXU0204PWR`) and `U23` (`TXU0102DCUR`) tie `OE` directly to `U3 VDD_EXT` (`1.8 V`) with `10 kΩ` pull-downs to GND, forcing all pins Hi-Z when `U3` is OFF. `GPIO45` (`10 kΩ` PD -> `VDD_SPI = 3.3 V`) and `GPIO46` (`100 kΩ` PD -> `LOG_MSG = 0`) strap cleanly without fighting internal pull-ups.

### 4.2 Fingerprint (`fp_r502a`), `muse_passcode_core.c` & Lock UI
- Standby: `3.3VT` stays powered (`~2 µA`), `Q5`/`Q6` keep `VCC_3.3V` OFF (`U15 P0.7 = 0`), and `GPIO47` (`FP_TX`) is driven LOW (`0 V`) to prevent back-powering `R502-A` through ESD diodes.
- Wake: Finger touch pulls `WAKEUP_N` LOW -> `U15 P1.1` -> `GPIO4` (`EXP_INT_N`) -> ESP32 wakes -> asserts `FP_PWR_EN = 1` (enforcing `>= 2.0 s` off-time since last power-down per `R502-A` manual) -> runs `GenImg`/`Search` match-on-module over `UART2` (`57600` baud) -> drops `UART2 TX` LOW and sets `FP_PWR_EN = 0`.
- **Unified unlock UI (`muse_passcode_core.c` + `muse_passcode_ui.c` + `FP1`):** Charm reuses upstream `muse_passcode_core.c` (SHA-256 salted PIN record, `5` free tries then `30 s -> 1 -> 2 -> 4 -> 5 min` backoff, auto-lock on screen-off / `5 min` idle, never during a Live turn). When `FP1` matches, `privacy_lock.c` clears the passcode lock state cleanly (bypassing PIN entry); after `5` failed `FP1` touches or if sensor is unavailable, `muse_passcode_ui.c` presents the `3×4` touch keypad on `EPD1`/`TP1`.

### 4.3 Privacy & Lock State Machine (`SW3` + `privacy_lock.c`)
- **`SW3 = MIC-OFF`** (`P1.5 = 0`, `P1.4 = 1`): `MIC_LIVE_N` floats HIGH (`100 kΩ` PU) so hardware P-FET `Q1` physically cuts `MK1` `VDD`; firmware mutes voice-capture UI and renders `[MIC OFF]` on `EPD1`.
- **`SW3 = LOCK`** (`P1.4 = 0`, `P1.5 = 1`): **`Q1` is ALSO hardware-OFF** (`MIC_LIVE_N = 1`); firmware disables `SW1` (`TALK`) and `SW2` (`SNAP`), clears unlocked session state, and locks via `muse_passcode_core.c`.
- **`SW3 = LIVE`** (`P1.4 = 1`, `P1.5 = 1`): `MIC_LIVE_N = 0` turns `Q1` ON (`MK1` powered); normal unlocked operation.

### 4.4 Deep-Sleep Wake & Pre-Sleep Shutdown
- **Active wake sources (`ext1` / `RTC_GPIO`):** `GPIO1` (`SW1 TALK`), `GPIO2` (`SW2 SNAP`), `GPIO3` (`SW4 POWER`), `GPIO4` (`EXP_INT_N`), `GPIO5` (`IMU_INT1`), `GPIO6` (`TP_INT_N` when armed).
- **Pre-sleep shutdown:** `FL_PWM = 0` (`GPIO21`), `U15` sets `FL_EN = 0` (`U14` to `0.5 µA` / Hi-Z), `AMP_SD_N = 0`, `CAM_PWR_EN = 0`, `FP_PWR_EN = 0` (`>= 2 s` timestamp recorded), `TP_RST_N = 0` (if touch wake disarmed).

## 5. Voice, Camera & Offline Store-and-Forward

- **Voice turn (`SW1`):** Assert `AMP_SD_N = 1` only for TTS playback (`U9 MAX98357A`); capture `16 kHz / 16-bit` mono PCM from `MK1` via `I2S0` (`GPIO38–41`), stream or buffer to flash `mg_queue` partition (and `/sdcard` overflow if mounted) when offline.
- **Photo note (`SW2`):** Assert `U15 P0.2 CAM_PWR_EN = 1`, wait for `U16` RC POR + SSCMA boot, trigger `640×480` JPEG capture (`<= 150 KB`) over `SPI2` (`camera_sscma.h`), immediately set `CAM_PWR_EN = 0`, render thumbnail/confirm on `EPD1` (`0.25 s` partial refresh), and upload or spool to `/sdcard`.

## 6. Flash Security & Bring-Up Verification Strategy

1. **Security:** Enable ESP32-S3 **Secure Boot v2** + **Flash Encryption** at initial bring-up; store Muse credentials and `muse_passcode_core` PIN hash in encrypted `nvs`.
2. **Host-native CI tests (`cmake` + `gcc`):** Pure-C unit tests (zero hardware required) covering `power_policy.c` Wi-Fi/LTE-M hysteresis, `expander_pca9535.c` shadow masks, `fp_r502a` `2 s` cooldown invariant, `privacy_lock.c` state transitions, and upstream `esp32/tests/test_muse_passcode.py`.
3. **Phase 0 dev-kit bench:** Bring up `ESP-IDF v6.0.3` + `ESP32-S3-N16R8` + `GDEY037T03-FT21` (`DESPI-C02`) + `Grove Vision AI V2` (`HX6538`) + `SIM7080G` breakout + `R502-A` before Rev A PCBA fabrication.
