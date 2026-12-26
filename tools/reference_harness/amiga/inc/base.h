#pragma once
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <assert.h>
#include <strings.h>
#include <string>
#include <vector>
typedef uint8_t uint8; typedef int8_t int8; typedef uint16_t uint16; typedef int16_t int16;
typedef uint32_t uint32; typedef int32_t int32; typedef unsigned int uint; typedef uint8_t byte;
#define ENABLE_EOB 1
template<class T> T CLIP(T v, T lo, T hi) { return v < lo ? lo : (v > hi ? hi : v); }
template<class T> T MIN(T a, T b) { return a < b ? a : b; }
template<class T> T MAX(T a, T b) { return a > b ? a : b; }
inline uint16 READ_BE_UINT16(const void *p) { const uint8 *b = (const uint8 *)p; return (b[0] << 8) | b[1]; }
#define debugC(...) do {} while (0)
#define warning(...) do {} while (0)
#define error(...) do { fprintf(stderr, __VA_ARGS__); abort(); } while (0)
#define MKTAG(a0,a1,a2,a3) ((uint32)((a3) | ((a2) << 8) | ((a1) << 16) | ((a0) << 24)))
#define scumm_strnicmp strncasecmp

enum { kDebugLevelSound = 1 };
namespace DisposeAfterUse { enum Flag { NO, YES }; }
namespace Common {
struct Mutex {};
struct StackLock { StackLock(const Mutex &) {} };
class String { std::string s; public: String() {} String(const char *c) : s(c ? c : "") {} String(const std::string &x) : s(x) {}
  const char *c_str() const { return s.c_str(); } bool empty() const { return s.empty(); } };
template<class T> class Array : public std::vector<T> { public: typedef typename std::vector<T>::iterator iterator; };
class ReadStream { public: virtual ~ReadStream() {} virtual uint32 read(void *d, uint32 n) = 0;
  uint8 readByte() { uint8 b = 0; read(&b, 1); return b; }
  uint16 readUint16BE() { uint8 b[2]; read(b, 2); return (b[0] << 8) | b[1]; }
  uint32 readUint32BE() { uint8 b[4]; read(b, 4); return ((uint32)b[0] << 24) | (b[1] << 16) | (b[2] << 8) | b[3]; } };
class SeekableReadStream : public ReadStream { public: const uint8 *d; uint32 n, p;
  SeekableReadStream(const uint8 *dd, uint32 nn) : d(dd), n(nn), p(0) {}
  uint32 read(void *o, uint32 k) override { if (p + k > n) k = n - p; memcpy(o, d + p, k); p += k; return k; }
  int32 pos() const { return p; } int32 size() const { return n; } void seek(int32 o) { p = o; } };
template<class Arg, class Res, class T> struct Functor1Mem { T *o; Res (T::*f)(Arg);
  Functor1Mem(T *oo, Res (T::*ff)(Arg)) : o(oo), f(ff) {} Res operator()(Arg a) { return (o->*f)(a); } };
}
