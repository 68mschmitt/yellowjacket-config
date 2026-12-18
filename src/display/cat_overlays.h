/* SPDX-License-Identifier: MIT */
#pragma once
#include <lvgl.h>

struct cat_overlay_tile {
    uint16_t image;
    uint8_t x, y;
};
struct cat_overlay_frame {
    uint8_t count;
    const struct cat_overlay_tile *tiles;
};
extern const lv_image_dsc_t cat_overlay_tiles[];

enum cat_scene {
    CAT_BASE, CAT_NUMBER, CAT_ARROWS, CAT_MOUSE, CAT_FUNCTIONS, CAT_SYSTEM,
    CAT_BRACKETS, CAT_NOMODS, CAT_RECSEL, CAT_PLAYSEL, CAT_RECORDING,
    CAT_LAYER_COUNT,
    CAT_MOUSE_SPRITE = CAT_LAYER_COUNT, CAT_RECORD_BADGE, CAT_SERIOUS_FACE,
    CAT_DESK, CAT_PERMITS, CAT_NOTE, CAT_SHEET, CAT_COIN, CAT_CHART, CAT_ROCKET,
    CAT_CASE, CAT_STAR, CAT_CHECK, CAT_SIGNAL, CAT_MAIL, CAT_HEART, CAT_FOLDER,
    CAT_SCENE_COUNT,
};

struct cat_activity {
    const char *name;
    uint8_t goal; /* Zero selects the timed mouse catch. */
    uint8_t icon[2];
    const char *captions[2][3]; /* normal/serious, then idle/press/success */
};

extern const struct cat_overlay_frame cat_overlay_frames[CAT_SCENE_COUNT][2];
extern const struct cat_activity cat_activities[CAT_LAYER_COUNT];
