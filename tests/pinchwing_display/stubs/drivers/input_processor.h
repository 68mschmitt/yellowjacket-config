#pragma once
#include <stdint.h>

/* Minimal host adapter for the round receiver's input processor. */
#define INPUT_EV_REL 2
#define INPUT_EV_MSC 4
#define INPUT_REL_X 0
#define INPUT_REL_Y 1
#define INPUT_REL_WHEEL 8
#define ZMK_INPUT_PROC_CONTINUE 0
#define DT_PROP_BY_IDX(node, prop, index) 3
struct device;
struct zmk_input_processor_state;
struct input_event {
    uint8_t sync, type;
    uint16_t code;
    int32_t value;
};
struct zmk_input_processor_driver_api {
    int (*handle_event)(const struct device *, struct input_event *, uint32_t, uint32_t,
                        struct zmk_input_processor_state *);
};
extern const struct zmk_input_processor_driver_api *test_rotation;
#define DEVICE_DT_INST_DEFINE(inst, init, pm, data, config, level, priority, driver) \
    const struct zmk_input_processor_driver_api *test_rotation = driver
