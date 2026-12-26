#pragma once
#include "base.h"
namespace Audio { class AudioStream { public: virtual ~AudioStream() {} virtual int readBuffer(int16 *b, const int n) = 0;
 virtual bool isStereo() const = 0; virtual int getRate() const = 0; virtual bool endOfData() const = 0; }; }
