#pragma once
typedef unsigned int atomic_t;
typedef unsigned int atomic_val_t;
static inline void atomic_inc(atomic_t *v) { ++*v; }
static inline atomic_val_t atomic_get(const atomic_t *v) { return *v; }
static inline atomic_val_t atomic_set(atomic_t *v, atomic_val_t value) {
    atomic_val_t previous = *v;
    *v = value;
    return previous;
}
static inline atomic_val_t atomic_or(atomic_t *v, atomic_val_t mask) {
    return atomic_set(v, *v | mask);
}
static inline atomic_val_t atomic_xor(atomic_t *v, atomic_val_t mask) {
    atomic_val_t previous = *v;
    *v ^= mask;
    return previous;
}
