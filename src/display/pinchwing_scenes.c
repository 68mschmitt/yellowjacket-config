/* SPDX-License-Identifier: MIT */
#include "pinchwing_scenes.h"
#include "cat_overlays.h"

#define TILE_LIMIT 24
struct scene_group {
    lv_obj_t *root;
    lv_obj_t *images[TILE_LIMIT];
    const struct cat_overlay_frame *current;
    int origin_x, origin_y;
};
static struct scene_group props, mouse, badge, face;
static lv_obj_t *accents[3];
static lv_obj_t *sleep_label;

static void create_group(struct scene_group *group, lv_obj_t *screen) {
    group->root = lv_obj_create(screen);
    lv_obj_remove_style_all(group->root);
    lv_obj_set_size(group->root, 240, 240);
    lv_obj_remove_flag(group->root, LV_OBJ_FLAG_SCROLLABLE);
    /* Only allocate image objects when first needed. Reuse them thereafter. */
}

static void show(struct scene_group *group, const struct cat_overlay_frame *frame) {
    if (group->current == frame) {
        return;
    }
    group->current = frame;
    for (unsigned int i = 0; i < TILE_LIMIT; i++) {
        if (frame && i < frame->count) {
            if (!group->images[i]) {
                group->images[i] = lv_image_create(group->root);
            }
            const struct cat_overlay_tile *tile = &frame->tiles[i];
            lv_image_set_src(group->images[i], &cat_overlay_tiles[tile->image]);
            lv_obj_set_pos(group->images[i], tile->x - group->origin_x,
                           tile->y - group->origin_y);
            lv_obj_remove_flag(group->images[i], LV_OBJ_FLAG_HIDDEN);
        } else if (group->images[i]) {
            lv_obj_add_flag(group->images[i], LV_OBJ_FLAG_HIDDEN);
        }
    }
}

void pinchwing_scenes_create(lv_obj_t *screen, lv_obj_t *cat) {
    /* The expression and tie follow the body even during warp and breathing. */
    create_group(&face, cat);
    face.origin_x = 24;
    face.origin_y = 92;
    lv_obj_set_size(face.root, 192, 96);
    create_group(&props, screen);
    create_group(&mouse, screen);
    mouse.origin_x = 72;
    mouse.origin_y = 144;
    lv_obj_set_size(mouse.root, 96, 48);
    for (int i = 0; i < 3; i++) {
        accents[i] = lv_image_create(screen);
        lv_obj_add_flag(accents[i], LV_OBJ_FLAG_HIDDEN);
    }
    create_group(&badge, screen);
    sleep_label = lv_label_create(screen);
    lv_label_set_text(sleep_label, "z Z");
    lv_obj_set_style_text_color(sleep_label, lv_color_hex(0x55ddff), 0);
    lv_obj_set_style_text_font(sleep_label, &lv_font_montserrat_14, 0);
    lv_obj_add_flag(sleep_label, LV_OBJ_FLAG_HIDDEN);
}

void pinchwing_scenes_foreground(void) {
    lv_obj_move_to_index(props.root, -1);
    lv_obj_move_to_index(mouse.root, -1);
    for (int i = 0; i < 3; i++) {
        lv_obj_move_to_index(accents[i], -1);
    }
    lv_obj_move_to_index(badge.root, -1);
    lv_obj_move_to_index(sleep_label, -1);
}

enum response { IDLE, ATTEMPT, SUCCESS };
static const uint8_t bounce[] = {0, 0, 12, 21, 26, 28, 26, 21, 12, 4, 0};
enum { REACTION_TICKS = sizeof(bounce) / sizeof(bounce[0]) };
static struct {
    enum response response;
    unsigned int streak, open, last_sides;
    uint32_t start;
    int x; /* Paw or impact position on the 240px display. */
} action;
static int mouse_x = 120, mouse_dx = 4;

/* Judge the last displayed position, before advancing the mouse. Only real
 * presses count; a held paw, a layer switch or a running animation cannot win. */
static void react(const struct pinchwing_frame *s) {
    uint32_t age = s->now - action.start;
    if (s->entered || s->sleeping || age >= 900) {
        action.streak = 0;
        action.open = 0;
    }
    if (s->entered || s->sleeping || age >= PINCHWING_FRAME_MS * REACTION_TICKS) {
        action.response = IDLE;
    }
    /* The next key immediately leaves a register selector. Animate its entry. */
    if (s->entered && (s->layer == CAT_RECSEL || s->layer == CAT_PLAYSEL)) {
        action.start = s->now;
        action.x = s->layer == CAT_RECSEL ? 68 : 168;
        action.response = SUCCESS;
        return;
    }
    bool pressed = s->layer == CAT_BRACKETS ? s->brackets != 0 : s->presses != 0;
    if (s->entered || s->sleeping || action.response == SUCCESS || !pressed) {
        return;
    }
    action.start = s->now;
    action.x = (s->sides & 1) ? 68 : 168;
    action.response = ATTEMPT;
    if (s->layer == CAT_MOUSE) {
        if (((s->sides & 1) && mouse_x <= 88) || ((s->sides & 2) && mouse_x >= 144)) {
            action.x = mouse_x;
            action.response = SUCCESS;
            mouse_dx = mouse_x < 120 ? 4 : -4;
        }
    } else if (s->layer == CAT_BRACKETS) {
        unsigned int open = s->brackets & 7;
        if ((action.open | open) & (s->brackets >> 3)) {
            action.response = SUCCESS;
        }
        action.open = open;
    } else {
        if (s->layer == CAT_BASE) {
            /* A drum roll needs alternating paws; a chord supplies two beats. */
            if (s->sides == 3) {
                action.streak += 2;
            } else {
                action.streak = action.last_sides == s->sides ? 1 : action.streak + 1;
            }
            action.last_sides = s->sides;
        } else {
            action.streak += s->presses;
        }
        if (action.streak >= cat_activities[s->layer].goal) {
            action.response = SUCCESS;
        }
    }
}

static void scurry(const struct pinchwing_frame *s, int tick) {
    int y = 179;
    if (s->entered) {
        mouse_x = 120;
        mouse_dx = 4;
    } else if (s->sleeping) {
        mouse_x = 168;
        mouse_dx = -4;
    } else if (action.response == SUCCESS) {
        /* Freeze on contact, then bounce toward the middle and resume the chase. */
        mouse_x = action.x + (120 - action.x) * tick / (REACTION_TICKS - 1);
        y -= bounce[tick];
    } else {
        mouse_x += mouse_dx;
        if (mouse_x <= 72 || mouse_x >= 168) {
            mouse_dx = -mouse_dx;
        }
        y += s->frame % 2;
    }
    show(&mouse, &cat_overlay_frames[CAT_MOUSE_SPRITE][mouse_dx < 0]);
    lv_obj_set_pos(mouse.root, mouse_x - 48, y - 35);
}

static void animate_accents(const struct pinchwing_frame *s, int tick) {
    bool win = action.response == SUCCESS;
    int count = win ? 3 : (action.response == ATTEMPT && tick < 6 && s->layer != CAT_MOUSE);
    for (int i = 0; i < 3; i++) {
        lv_obj_t *image = accents[i];
        if (i >= count) {
            lv_obj_add_flag(image, LV_OBJ_FLAG_HIDDEN);
            continue;
        }
        int lane = win ? i - 1 : 0;
        int x = action.x + lane * (13 + 2 * tick);
        int y = 151 - 5 * tick + (lane ? 9 : 0);
        unsigned int icon = cat_activities[s->layer].icon[s->serious];
        if (s->layer == CAT_NUMBER || s->layer == CAT_BRACKETS) {
            /* A shower of coins or hearts springs up out of the prop. */
            x = 120 + lane * (16 + 5 * tick);
            y = 110 + 2 * (tick - 5) * (tick - 5) + (lane ? 8 : 0);
        } else if (s->layer == CAT_ARROWS) {
            x = 132 + 6 * tick - 11 * i;
            y = 160 - 6 * tick + 9 * i;
            if (i) {
                icon = CAT_STAR;
            }
        } else if (s->layer == CAT_FUNCTIONS && !s->serious) {
            x = 183 + lane * (10 + tick);
        }
        /* Accents are drawn inside a single tile centred on (108,132). */
        const struct cat_overlay_tile *tile = cat_overlay_frames[icon][0].tiles;
        const lv_image_dsc_t *src = &cat_overlay_tiles[tile->image];
        if (lv_image_get_src(image) != src) {
            lv_image_set_src(image, src);
        }
        lv_obj_set_pos(image, x + tile->x - 108, y + tile->y - 132);
        lv_obj_remove_flag(image, LV_OBJ_FLAG_HIDDEN);
    }
}

const char *pinchwing_scenes_update(const struct pinchwing_frame *s) {
    react(s);
    int tick = (s->now - action.start) / PINCHWING_FRAME_MS;
    unsigned int phase = s->sleeping ? 0 : (s->frame / (s->active ? 2 : 6)) % 2;
    unsigned int prop = s->layer;
    if (s->serious) {
        if (prop == CAT_BASE) {
            prop = CAT_DESK;
        } else if (prop == CAT_FUNCTIONS) {
            prop = CAT_PERMITS;
        }
        if (prop == CAT_DESK || prop == CAT_PERMITS) {
            phase = action.response != IDLE && tick < 3;
        }
    }
    show(&face, s->serious ? &cat_overlay_frames[CAT_SERIOUS_FACE][phase] : NULL);
    show(&props, &cat_overlay_frames[prop][phase]);
    if (s->layer == CAT_MOUSE) {
        scurry(s, tick);
    } else {
        show(&mouse, NULL);
    }
    animate_accents(s, tick);
    show(&badge, s->recording ? &cat_overlay_frames[CAT_RECORD_BADGE][(s->frame / 5) % 2] : NULL);
    if (s->entered) {
        lv_label_set_text_static(sleep_label, s->serious ? "OOO" : "z Z");
    }
    if (s->sleeping) {
        lv_obj_remove_flag(sleep_label, LV_OBJ_FLAG_HIDDEN);
        lv_obj_set_pos(sleep_label, 182, 101 - (int)(s->frame % 20) / 3);
        if (s->serious) {
            return "Billable nap";
        }
        return s->layer == CAT_MOUSE ? "truce until further notice" : "catnap on the job";
    }
    lv_obj_add_flag(sleep_label, LV_OBJ_FLAG_HIDDEN);
    enum response caption = action.response;
    if (caption == ATTEMPT && tick >= 6) {
        caption = IDLE;
    }
    return cat_activities[s->layer].captions[s->serious][caption];
}
