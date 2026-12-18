/* SPDX-License-Identifier: MIT */
#define DT_DRV_COMPAT zmk_behavior_pinchwing_serious

#include <drivers/behavior.h>
#include <zmk/behavior.h>
#include "../display/pinchwing_pet.h"

static int pressed(struct zmk_behavior_binding *binding, struct zmk_behavior_binding_event event) {
    pinchwing_pet_toggle_serious();
    return ZMK_BEHAVIOR_OPAQUE;
}

static int released(struct zmk_behavior_binding *binding, struct zmk_behavior_binding_event event) {
    return ZMK_BEHAVIOR_OPAQUE;
}

static const struct behavior_driver_api api = {
    .locality = BEHAVIOR_LOCALITY_CENTRAL,
    .binding_pressed = pressed,
    .binding_released = released,
};

BEHAVIOR_DT_INST_DEFINE(0, NULL, NULL, NULL, NULL, POST_KERNEL,
                        CONFIG_KERNEL_INIT_PRIORITY_DEFAULT, &api);
