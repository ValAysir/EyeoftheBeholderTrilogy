#pragma once
#include "audiostream.h"
namespace Audio { struct SoundHandle {}; class Mixer { public: Common::Mutex m; enum SoundType { kPlainSoundType }; enum { kMaxChannelVolume = 255 };
 int getOutputRate() { return 44100; } Common::Mutex &mutex() { return m; }
 void playStream(SoundType, SoundHandle *, AudioStream *, int, int, int, DisposeAfterUse::Flag, bool) {} void stopHandle(SoundHandle) {} }; }
struct OSystem { Audio::Mixer mx; Audio::Mixer *getMixer() { return &mx; } };
extern OSystem *g_system;
