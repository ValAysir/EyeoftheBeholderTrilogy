#pragma once
#include "base.h"
typedef int32 frac_t;
enum { FRAC_BITS = 16, FRAC_LO_MASK = ((1L << FRAC_BITS) - 1), FRAC_HI_MASK = ((1L << FRAC_BITS) - 1) << FRAC_BITS };
#define FRAC_ONE (1L << FRAC_BITS)
inline frac_t doubleToFrac(double v) { return (frac_t)(v * FRAC_ONE); }
inline int fracToInt(frac_t v) { return v >> FRAC_BITS; }
