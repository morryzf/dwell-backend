// 顺着形的方向收颜色 (ictus.kuwahara 的同一个算法)，一行一行算，几条线程分着来。
#include <math.h>
static float E[1025]; static int ok = 0;
void init(void) { for (int i = 0; i <= 1024; i++) E[i] = expf(-2.2f * i / 1024.0f); ok = 1; }
static inline float at2(float y, float x) {
    float ax = fabsf(x), ay = fabsf(y), mx = ax > ay ? ax : ay, mn = ax > ay ? ay : ax; if (mx < 1e-12f) return 0.0f;
    float a = mn / mx, s = a * a, r = a * (0.99997726f + s * (-0.33262347f + s * (0.19354346f + s * (-0.11643287f + s * (0.05265332f + s * -0.01172120f)))));
    if (ay > ax) r = 1.57079637f - r; if (x < 0) r = 3.14159274f - r; return y < 0 ? -r : r;
}
void kuw(const float *c, const float *th, const float *an, int h, int w, int r, float R, int y0, int y1, float *out) {
    const float sp = 0.78539816f, hw = 0.39269908f * 1.35f, k_ = sp / hw;
    for (int y = y0; y < y1; y++) for (int x = 0; x < w; x++) {
        int i = y * w + x; float al = 1.0f + .9f * an[i], co = cosf(th[i]), si = sinf(th[i]), i1 = 1.0f / (R * al), i2 = al / R, W[8] = {0}, m[8][3] = {{0}}, s[8][3] = {{0}};
        for (int dy = -r; dy <= r; dy++) { int yy = y + dy; yy = yy < 0 ? 0 : yy >= h ? h - 1 : yy; const float *row = c + (long)yy * w * 3;
            for (int dx = -r; dx <= r; dx++) {
                float u = (co * dx + si * dy) * i1, v = (-si * dx + co * dy) * i2, d2 = u * u + v * v; if (d2 > 1.0f) continue;
                int xx = x + dx; xx = xx < 0 ? 0 : xx >= w ? w - 1 : xx; const float *p = row + xx * 3; float g = E[(int)(d2 * 1024.0f)], t = at2(v, u) / sp, fl = floorf(t), f = t - fl; int k0 = ((int)fl) & 7;
                for (int e = 0; e < 2; e++) { float q = 1.0f - (e ? 1.0f - f : f) * k_; if (q <= 0) continue; q *= g; int k = (k0 + e) & 7; W[k] += q; for (int j = 0; j < 3; j++) { float z = q * p[j]; m[k][j] += z; s[k][j] += z * p[j]; } }
            } }
        float mW = 0; for (int k = 0; k < 8; k++) mW += W[k]; mW /= 8.0f; double nu[3] = {0}, de = 0;
        for (int k = 0; k < 8; k++) { float n = W[k] > 1e-6f ? W[k] : 1e-6f, va = 0, mu[3]; for (int j = 0; j < 3; j++) { mu[j] = m[k][j] / n; float q = s[k][j] / n - mu[j] * mu[j]; va += q > 0 ? sqrtf(q) : 0; } double b = 255.0 * va; b = b * b; b = b * b; double cl = W[k] / (mW + 1e-6f) * 2.0f - .5f; cl = cl < 0 ? 0 : cl > 1 ? 1 : cl; double t = (1.0 / (1.0 + b) + 1e-12) * cl + 1e-20; for (int j = 0; j < 3; j++) nu[j] += t * mu[j]; de += t; }
        for (int j = 0; j < 3; j++) out[i * 3 + j] = (float)(nu[j] / de);
    }
}
