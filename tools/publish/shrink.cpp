// shrink.cpp — rate-distortion optimised .bct textures: rewrites BC7/BC5/BC4 blocks so that gzip finds more repeats (same format, same size in memory, much smaller on the wire).
// build: see tools/publish/shrink.py (needs github.com/richgel999/bc7enc_rdo, MIT). usage: shrink in.bct out.bct lambda [skipTopMips]
#include "ert.h"
#include "bc7decomp.h"
#include "rgbcx.h"
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <vector>
#include <cmath>
#include <algorithm>
using std::vector; typedef ert::color_rgba C;
static bool u7(const void* b, C* p, uint32_t, void*) { return bc7decomp::unpack_bc7(b, (bc7decomp::color_rgba*)p); }
static bool u4(const void* b, C* p, uint32_t, void*) { memset(p, 0, 64); rgbcx::unpack_bc4(b, (uint8_t*)p, 4); return true; }
int main(int c, char** v) {
  FILE* f = fopen(v[1], "rb"); fseek(f, 0, SEEK_END); long n = ftell(f); rewind(f); vector<uint8_t> d(n); if (fread(d.data(), 1, n, f) != (size_t)n) return 1; fclose(f);
  float lam = atof(v[3]); int skip = c > 4 ? atoi(v[4]) : 0; uint32_t* h = (uint32_t*)d.data(); uint32_t fmt = h[1], w = h[2], hh = h[3], mips = h[4], bs = fmt == 3 ? 8 : 16; if (h[0] != 0x31544342 || fmt > 3) return 2;
  size_t off = 20, from = 20; double se = 0, np = 0; uint32_t W = w, H = hh; skip = std::min<int>(skip, mips - 1);
  for (uint32_t m = 0; m < mips; m++) { uint32_t nb = ((W + 3) / 4) * ((H + 3) / 4); if ((int)m < skip) from = off + (size_t)nb * bs;
    if ((int)m >= skip && lam > 0 && nb >= 64) for (int ch = 0; ch < (fmt == 2 ? 2 : 1); ch++) { uint8_t* B = d.data() + off + ch * 8; bool b7 = fmt < 2; auto U = b7 ? u7 : u4;
      vector<C> px(nb * 16), q(16); for (uint32_t i = 0; i < nb; i++) U(B + (size_t)i * bs, &px[i * 16], 0, 0);
      ert::reduce_entropy_params p; p.m_lambda = lam; p.m_lookback_window_size = b7 ? 128 : 128; p.m_try_two_matches = true; p.m_skip_zero_mse_blocks = false; p.m_smooth_block_max_mse_scale = b7 ? 35.f : 20.f; if (!b7) for (int k = 1; k < 4; k++) p.m_color_weights[k] = 0;
      if (b7 && fmt == 0) { p.m_color_weights[0] = 2; p.m_color_weights[1] = 3; p.m_color_weights[2] = 1; p.m_color_weights[3] = 2; }
      uint32_t mod = 0; ert::reduce_entropy(B, nb, bs, b7 ? 16 : 8, 4, 4, b7 ? 4 : 1, px.data(), p, mod, U, nullptr);
      if ((int)m == skip) for (uint32_t i = 0; i < nb; i++) { U(B + (size_t)i * bs, q.data(), 0, 0); for (int k = 0; k < 16; k++) for (int e = 0; e < (b7 ? 3 : 1); e++) { double x = q[k].m_c[e] - (double)px[i * 16 + k].m_c[e]; se += x * x; np++; } } }
    off += (size_t)nb * bs; W = std::max(1u, W >> 1); H = std::max(1u, H >> 1); }
  h[2] = std::max(1u, w >> skip); h[3] = std::max(1u, hh >> skip); h[4] = mips - skip;
  f = fopen(v[2], "wb"); fwrite(d.data(), 1, 20, f); fwrite(d.data() + from, 1, off - from, f); fclose(f); printf("%u %ux%u psnr %.2f\n", fmt, h[2], h[3], np ? 10 * log10(255. * 255. / std::max(1e-9, se / np)) : 99.); }
