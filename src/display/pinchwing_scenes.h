/* SPDX-License-Identifier: MIT */
#pragma once
#include <lvgl.h>

#define PINCHWING_FRAME_MS 100

struct pinchwing_frame {
    uint32_t now;
    unsigned int frame, layer, presses, sides, brackets;
    bool entered, serious, recording, sleeping, active;
};

void pinchwing_scenes_create(lv_obj_t *screen, lv_obj_t *cat);
const char *pinchwing_scenes_update(const struct pinchwing_frame *state);
/* Raise props above resting paws, before animated paws are raised above props. */
void pinchwing_scenes_foreground(void);
