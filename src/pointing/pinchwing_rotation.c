/* SPDX-License-Identifier: MIT */
#define DT_DRV_COMPAT zmk_input_processor_pinchwing_rotation

#include <drivers/input_processor.h>
#include <zephyr/kernel.h>
#include <zmk/keymap.h>

/* Use the same layer as the listener, including when another layer is on top. */
#define MOUSE_LAYER DT_PROP_BY_IDX(DT_PATH(mouse_listener, mouse_layer), layers, 0)

static int rotate_locked(const struct device *dev, struct input_event *event,
                         uint32_t param1, uint32_t param2, struct zmk_input_processor_state *state) {
    ARG_UNUSED(dev);
    ARG_UNUSED(param1);
    ARG_UNUSED(param2);
    ARG_UNUSED(state);
    if (event->type == INPUT_EV_REL && zmk_keymap_layer_locked(MOUSE_LAYER)) {
        /* Screen coordinates: +Y points down. Right becomes down, down becomes left. */
        if (event->code == INPUT_REL_X) {
            event->code = INPUT_REL_Y;
        } else if (event->code == INPUT_REL_Y) {
            event->code = INPUT_REL_X;
            event->value = -event->value;
        }
    }
    return ZMK_INPUT_PROC_CONTINUE;
}

static const struct zmk_input_processor_driver_api api = {.handle_event = rotate_locked};

DEVICE_DT_INST_DEFINE(0, NULL, NULL, NULL, NULL, POST_KERNEL,
                      CONFIG_KERNEL_INIT_PRIORITY_DEFAULT, &api);
