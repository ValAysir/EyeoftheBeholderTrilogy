#include "mame_core.cpp"
#include "adlib_drv.cpp"
#include <vector>
// Usage: harness DATFILE track volume callbacks rate out.raw regs.txt
static MAME::FM_OPL *g_opl; static FILE *g_regs; static int g_tick;
struct RecOPL : OPL::OPL { void writeReg(int r, int v) override { if (g_regs) fprintf(g_regs, "%d %02x %02x\n", g_tick, r & 0xff, v & 0xff); MAME::OPLWriteReg(g_opl, r, v); } };
::OPL::OPL *OPL::Config::create() { return new RecOPL(); }
int main(int argc, char **argv) {
	FILE *f = fopen(argv[1], "rb"); std::vector<uint8> buf(1 << 20); size_t n = fread(buf.data(), 1, buf.size(), f); fclose(f);
	int track = atoi(argv[2]), vol = atoi(argv[3]), cbs = atoi(argv[4]), rate = atoi(argv[5]);
	MAME::OPLBuildTables(16, 4096);
	g_opl = MAME::OPLCreate(OPL_TYPE_YM3812, 3579545, rate);
	g_regs = fopen(argv[7], "w");
	Kyra::AdLibDriver *drv = new Kyra::AdLibDriver(nullptr, 1);
	drv->initDriver();
	uint8 *data = new uint8[n - 120]; memcpy(data, buf.data() + 120, n - 120);
	drv->setMusicVolume(255);
	drv->setSoundData(data, n - 120);
	uint8 id = buf[track];
	if (id != 0xFF) drv->startSound(id, vol);
	FILE *out = fopen(argv[6], "wb");
	long acc = 0; std::vector<int16> samples;
	for (g_tick = 0; g_tick < cbs; g_tick++) {
		drv->callback();
		acc += rate; int cnt = acc / 72; acc -= cnt * 72;
		samples.resize(cnt); MAME::YM3812UpdateOne(g_opl, samples.data(), cnt);
		fwrite(samples.data(), 2, cnt, out);
	}
	fclose(out); fclose(g_regs);
	return 0;
}
