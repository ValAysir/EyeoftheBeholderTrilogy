// Reference tool (not part of the game): prints, for one raw AESOP "1.10"
// shape-table resource, "sub width height sha1(pixels) sha1(mask)" per shape,
// decoded by Thirdeye's own GRAPHICS::Bitmap (github.com/psi29a/thirdeye, GPLv3).
#include "bitmap.hpp"
#include <cstdio>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

// Minimal SHA-1 (public-domain style), enough for fixture hashes.
static std::string sha1(const std::vector<uint8_t>& m) {
	uint32_t h[5] = {0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0};
	std::vector<uint8_t> d(m);
	uint64_t bits = (uint64_t)m.size() * 8;
	d.push_back(0x80);
	while (d.size() % 64 != 56) d.push_back(0);
	for (int i = 7; i >= 0; --i) d.push_back((bits >> (i * 8)) & 0xff);
	auto rol = [](uint32_t x, int n) { return (x << n) | (x >> (32 - n)); };
	for (size_t c = 0; c < d.size(); c += 64) {
		uint32_t w[80];
		for (int i = 0; i < 16; ++i)
			w[i] = d[c + 4*i] << 24 | d[c + 4*i + 1] << 16 | d[c + 4*i + 2] << 8 | d[c + 4*i + 3];
		for (int i = 16; i < 80; ++i) w[i] = rol(w[i-3] ^ w[i-8] ^ w[i-14] ^ w[i-16], 1);
		uint32_t a = h[0], b = h[1], cc = h[2], dd = h[3], e = h[4];
		for (int i = 0; i < 80; ++i) {
			uint32_t f, k;
			if (i < 20) { f = (b & cc) | (~b & dd); k = 0x5A827999; }
			else if (i < 40) { f = b ^ cc ^ dd; k = 0x6ED9EBA1; }
			else if (i < 60) { f = (b & cc) | (b & dd) | (cc & dd); k = 0x8F1BBCDC; }
			else { f = b ^ cc ^ dd; k = 0xCA62C1D6; }
			uint32_t t = rol(a, 5) + f + e + k + w[i];
			e = dd; dd = cc; cc = rol(b, 30); b = a; a = t;
		}
		h[0] += a; h[1] += b; h[2] += cc; h[3] += dd; h[4] += e;
	}
	char out[41];
	for (int i = 0; i < 5; ++i) std::snprintf(out + 8*i, 9, "%08x", h[i]);
	return out;
}

int main(int argc, char** argv) {
	if (argc != 2) { std::fprintf(stderr, "usage: bitmap_dump <resource.bin>\n"); return 2; }
	std::ifstream f(argv[1], std::ios::binary);
	std::vector<uint8_t> data((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
	GRAPHICS::Bitmap bm(data);
	for (uint16_t i = 0; i < bm.getNumberOfBitmaps(); ++i) {
		try {
			uint16_t w = bm.getWidth(i), h = bm.getHeight(i);
			std::vector<uint8_t> mask;
			std::vector<uint8_t> px = bm.decodeVFXShapeMasked(i, mask);
			std::printf("%u %u %u %s %s\n", i, w, h, sha1(px).c_str(), sha1(mask).c_str());
		} catch (const std::exception& e) {
			std::printf("%u error\n", i);
		}
	}
	return 0;
}
