#pragma once
#include "base.h"
enum { ID_FORM = MKTAG('F','O','R','M'), ID_NAME = MKTAG('N','A','M','E'), ID_BODY = MKTAG('B','O','D','Y'),
       ID_VHDR = MKTAG('V','H','D','R'), ID_ANNO = MKTAG('A','N','N','O'), ID_8SVX = MKTAG('8','S','V','X') };
namespace Common {
struct IFFChunk { uint32 _type; uint32 _size; ReadStream *_stream; };
class IFFParser {
public:
  SeekableReadStream *_st; uint32 _formType; uint32 _formEnd;
  IFFParser(SeekableReadStream *s) : _st(s) {
    uint32 id = s->readUint32BE(); uint32 size = s->readUint32BE(); assert(id == ID_FORM);
    _formEnd = s->pos() + size; _formType = s->readUint32BE(); }
  virtual ~IFFParser() {}
  template<class F> void parse(F &cb) {
    while (_st->pos() + 8 <= (int32)_formEnd) {
      IFFChunk c; c._type = _st->readUint32BE(); c._size = _st->readUint32BE();
      uint32 start = _st->pos();
      SeekableReadStream sub(_st->d + start, c._size); c._stream = &sub;
      bool stop = cb(c);
      _st->seek(start + c._size + (c._size & 1));
      if (stop) break;
    }
    if (_st->pos() < (int32)_formEnd) _st->seek(_formEnd);
  }
};
}
