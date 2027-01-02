// AV1 encoder for seamless loops. The first and last frames of a clip are normally its worst-coded ones, and they meet at the seam.
// Here the quantiser is fine at both ends and ordinary in between, and the keyframe is not blended with the frames after it.
// loopenc WIDTH HEIGHT FPS FRAMES CQ CQ_END HEAD TAIL SPEED < yuv420p10le > out.ivf
#include <aom/aom_encoder.h>
#include <aom/aomcx.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void die(aom_codec_ctx_t *c, const char *s) { fprintf(stderr, "%s: %s %s\n", s, c ? aom_codec_error(c) : "", c && aom_codec_error_detail(c) ? aom_codec_error_detail(c) : ""); exit(1); }
static void le(unsigned char *p, unsigned long long v, int n) { while (n--) { *p++ = v & 255; v >>= 8; } }

int main(int argc, char **argv) {
  if (argc != 10) die(NULL, "usage: loopenc WIDTH HEIGHT FPS FRAMES CQ CQ_END HEAD TAIL SPEED");
  int a[9]; for (int i = 0; i < 9; i++) a[i] = atoi(argv[i + 1]);
  int w = a[0], h = a[1], n = a[3], cq = a[4], end = a[5], head = a[6], tail = a[7], in = 0, out = 0, flushed = 0;
  aom_codec_enc_cfg_t g; aom_codec_ctx_t c; aom_codec_iface_t *av1 = aom_codec_av1_cx();
  if (aom_codec_enc_config_default(av1, &g, AOM_USAGE_GOOD_QUALITY)) die(NULL, "config");
  g.g_w = w; g.g_h = h; g.g_timebase.num = 1; g.g_timebase.den = a[2]; g.g_threads = 8; g.g_lag_in_frames = 35;
  g.g_bit_depth = AOM_BITS_10; g.g_input_bit_depth = 10; g.rc_end_usage = AOM_Q; g.kf_max_dist = g.kf_min_dist = 9999; g.kf_mode = AOM_KF_DISABLED;
  if (aom_codec_enc_init(&c, av1, &g, AOM_CODEC_USE_HIGHBITDEPTH)) die(&c, "init");
#define SET(k, v) if (aom_codec_control(&c, k, v)) die(&c, #k)
  SET(AOME_SET_CPUUSED, a[8]); SET(AV1E_SET_ROW_MT, 1); SET(AV1E_SET_TILE_COLUMNS, 1); SET(AV1E_SET_COLOR_PRIMARIES, 1);
  SET(AV1E_SET_ENABLE_KEYFRAME_FILTERING, 0);
  SET(AV1E_SET_TRANSFER_CHARACTERISTICS, 13); SET(AV1E_SET_MATRIX_COEFFICIENTS, 1); SET(AV1E_SET_COLOR_RANGE, 0);
  aom_image_t *im = aom_img_alloc(NULL, AOM_IMG_FMT_I42016, w, h, 32); if (!im) die(NULL, "memory");
  im->bit_depth = 10;
  unsigned char f[32] = "DKIF"; le(f + 6, 32, 2); memcpy(f + 8, "AV01", 4); le(f + 12, w, 2); le(f + 14, h, 2); le(f + 16, a[2], 4); le(f + 20, 1, 4); le(f + 24, n, 4);
  fwrite(f, 1, 32, stdout);
  while (!flushed) {
    // distance of the next coded frame from either end, 0 at the seam and 1 in the body of the clip
    double x = head ? (double)out / head : 1, y = tail ? (double)(n - 1 - out) / tail : 1, t = x < y ? x : y;
    if (t > 1) t = 1;
    if (t < 0) t = 0;
    SET(AOME_SET_CQ_LEVEL, (int)(end + (cq - end) * t + .5));
    int more = in < n;
    if (more)
      for (int p = 0; p < 3; p++)
        for (int y = 0; y < (p ? (h + 1) / 2 : h); y++)
          if (fread(im->planes[p] + y * im->stride[p], 2, p ? (w + 1) / 2 : w, stdin) != (size_t)(p ? (w + 1) / 2 : w)) die(NULL, "short input");
    if (aom_codec_encode(&c, more ? im : NULL, in, 1, 0)) die(&c, "encode");
    in += more;
    aom_codec_iter_t it = NULL; const aom_codec_cx_pkt_t *k; int got = 0;
    while ((k = aom_codec_get_cx_data(&c, &it)))
      if (k->kind == AOM_CODEC_CX_FRAME_PKT) {
        unsigned char b[12]; le(b, k->data.frame.sz, 4); le(b + 4, k->data.frame.pts, 8);
        fwrite(b, 1, 12, stdout); fwrite(k->data.frame.buf, 1, k->data.frame.sz, stdout); out++; got = 1;
      }
    flushed = !more && !got;
  }
  if (out != n) { fprintf(stderr, "%d frames coded instead of %d\n", out, n); return 1; }
  return aom_codec_destroy(&c) || fflush(stdout);
}
