/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Non-forking FreeInk Uc8253MurphyDriver + muse_eink::BoardRendering adapter.
 */

#include "charm_display.h"

#if defined(ESP_PLATFORM)
#include <BoardConfig.h>
#include <EInkDisplay.h>

#include "board_charm.h"
#include "eink/muse_eink_board.h"
#include "expander_pca9535.h"
#include "spi2_bus.h"

extern "C" void freeink_board_epd_reset(bool high)
{
    charm_exp_t *exp = static_cast<charm_exp_t *>(board_charm_expander());
    if (exp && exp->initialized) {
        (void)charm_exp_set_pin(exp, CHARM_EXP_EPD_RST_N, high);
    }
}

extern "C" void charm_display_freeink_configure_board(void)
{
    /* Configure BoardConfig::ACTIVE before EInkDisplay::begin() runs inside muse_ui_start().
     * This prevents stock MURPHY_M3 pins (GPIO3..8) from clobbering Charm's I2C0/buttons. */
    ::BoardConfig::ACTIVE.display = {
        static_cast<int8_t>(CHARM_GPIO_SPI2_SCLK),
        static_cast<int8_t>(CHARM_GPIO_SPI2_MOSI),
        static_cast<int8_t>(CHARM_GPIO_EPD_CS_N),
        static_cast<int8_t>(CHARM_GPIO_EPD_DC),
        ::BoardConfig::PIN_UNASSIGNED, /* RST handled via PCA9535 + freeink_board_epd_reset */
        static_cast<int8_t>(CHARM_GPIO_EPD_BUSY),
        ::BoardConfig::PIN_UNASSIGNED,
    };
    ::BoardConfig::ACTIVE.displaySpiHz = CHARM_SPI2_EPD_HZ;
    ::BoardConfig::ACTIVE.sd = {
        static_cast<int8_t>(CHARM_GPIO_SPI2_SCLK),
        static_cast<int8_t>(CHARM_GPIO_SPI2_MISO),
        static_cast<int8_t>(CHARM_GPIO_SPI2_MOSI),
        static_cast<int8_t>(CHARM_GPIO_SD_CS_N),
        ::BoardConfig::PIN_UNASSIGNED,
        false,
    };
    ::BoardConfig::ACTIVE.frontlight.gpio = static_cast<int8_t>(CHARM_GPIO_FL_PWM);
    ::BoardConfig::ACTIVE.frontlight.pwmFrequency = CHARM_FL_PWM_HZ;
    ::BoardConfig::ACTIVE.frontlight.pwmResolutionBits = static_cast<uint8_t>(CHARM_FL_PWM_RES_BITS);
    ::BoardConfig::ACTIVE.frontlight.activeHigh = true;
}

namespace muse_eink {
namespace {
EInkDisplay *s_freeink_disp = nullptr;
bool s_pending = false;

void charm_eink_begin(void *display)
{
    charm_display_freeink_configure_board();
    s_freeink_disp = static_cast<EInkDisplay *>(display);
    s_pending = false;
}

void charm_eink_present(bool clean)
{
    if (!s_freeink_disp) {
        return;
    }
    if (charm_spi2_acquire(CHARM_SPI2_DEV_EPD, 5000) != ESP_OK) {
        s_pending = true;
        return;
    }
    s_freeink_disp->displayBuffer(clean ? EInkDisplay::FULL_REFRESH
                                        : EInkDisplay::FAST_REFRESH,
                                  false);
    s_pending = false;
    (void)charm_spi2_release(CHARM_SPI2_DEV_EPD);
}

void charm_eink_invalidate()
{
    s_pending = true;
}

bool charm_eink_pending()
{
    return s_pending;
}

const BoardRendering s_charm_rendering = {
    charm_eink_begin,
    charm_eink_present,
    charm_eink_invalidate,
    charm_eink_pending,
};
}  // namespace
}  // namespace muse_eink

extern "C" const muse_eink::BoardRendering *__wrap__ZN9muse_eink15board_renderingEv(void)
{
    return &muse_eink::s_charm_rendering;
}
#endif
