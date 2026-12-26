#include "base.h"
#include "audio/mixer.h"
OSystem g_sys; OSystem *g_system = &g_sys;
#define private public
#define protected public
#include "audiomaster2.cpp"
#include "paula.cpp"
using namespace Kyra;
// usage: harness out.raw seconds sound file1 [file2 ...]  (files: unpacked IFF)
int main(int argc, char **argv) {
  Audio::Mixer mixer;
  AudioMaster2 drv(&mixer); drv.init(); drv.setMusicVolume(192); drv.setSoundEffectVolume(192);
  std::vector<std::vector<uint8> > bufs;
  for (int i = 4; i < argc; i++) { FILE *f = fopen(argv[i], "rb"); std::vector<uint8> b; int c; while ((c = fgetc(f)) != EOF) b.push_back(c); fclose(f);
    bufs.push_back(b); Common::SeekableReadStream s(bufs.back().data(), b.size()); drv.loadRessourceFile(&s); }
  if (!drv.startSound(argv[3])) { fprintf(stderr, "no sound %s\n", argv[3]); return 1; }
  int n = (int)(atof(argv[2]) * 44100);
  std::vector<int16> out(n * 2);
  AudioMaster2Internal *p = drv._am2i;
  for (int k = 0; k < n; k += 882) p->readBuffer(out.data() + k * 2, 882 * 2);
  FILE *o = fopen(argv[1], "wb"); fwrite(out.data(), 2, n * 2, o); fclose(o);
  return 0;
}
