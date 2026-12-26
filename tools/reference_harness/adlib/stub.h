#pragma once
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <assert.h>
typedef uint8_t uint8; typedef int8_t int8; typedef uint16_t uint16; typedef int16_t int16;
typedef uint32_t uint32; typedef int32_t int32; typedef unsigned int uint; typedef uint8_t byte;
#define ARRAYSIZE(x) ((int)(sizeof(x) / sizeof(x[0])))
template<class T> T CLIP(T v, T lo, T hi) { return v < lo ? lo : (v > hi ? hi : v); }
inline uint16 READ_LE_UINT16(const void *p) { const uint8 *b = (const uint8 *)p; return b[0] | (b[1] << 8); }
inline uint16 READ_BE_UINT16(const void *p) { const uint8 *b = (const uint8 *)p; return (b[0] << 8) | b[1]; }
#define debugC(...) do {} while (0)
#define warning(...) do {} while (0)
#define error(...) abort()
namespace Common {
struct Mutex {};
struct StackLock { StackLock(const Mutex &) {} };
struct RandomSource { uint32 s; RandomSource(const char *) : s(1) {} uint getRandomBit() { s = s * 1103515245 + 12345; return (s >> 16) & 1; } };
template<class R, class T> struct Functor0Mem { Functor0Mem(T *, R (T::*)()) {} };
}
namespace Audio { class Mixer; }
