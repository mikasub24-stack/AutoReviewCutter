// Small CPU rasterizer for the carpentry-tips video.
// Perspective camera, one soft sun (PCSS shadow map), sky ambient with a
// heightfield ambient-occlusion pass, procedural solid wood, brass, plaster,
// clear acrylic. Geometry arrives per frame as plain triangle arrays.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

struct V3 {
    float x, y, z;
    V3() : x(0), y(0), z(0) {}
    V3(float a, float b, float c) : x(a), y(b), z(c) {}
    explicit V3(const float* p) : x(p[0]), y(p[1]), z(p[2]) {}
};
static inline V3 operator+(V3 a, V3 b) { return V3(a.x + b.x, a.y + b.y, a.z + b.z); }
static inline V3 operator-(V3 a, V3 b) { return V3(a.x - b.x, a.y - b.y, a.z - b.z); }
static inline V3 operator*(V3 a, float s) { return V3(a.x * s, a.y * s, a.z * s); }
static inline V3 operator*(V3 a, V3 b) { return V3(a.x * b.x, a.y * b.y, a.z * b.z); }
static inline float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline V3 cross(V3 a, V3 b) { return V3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
static inline V3 norm(V3 a) { float l = std::sqrt(dot(a, a)); return l > 1e-12f ? a * (1.0f / l) : V3(0, 0, 1); }
static inline float clampf(float v, float a, float b) { return v < a ? a : (v > b ? b : v); }
static inline float sat(float v) { return clampf(v, 0.f, 1.f); }
static inline float pow5(float v) { float v2 = v * v; return v2 * v2 * v; }
// e^x, error under 0.01 %, without the slow maths library of MinGW
static inline float fexp(float x) {
    x = clampf(x * 1.4426950409f, -120.0f, 120.0f);
    float w = std::floor(x), t = x - w;
    union { uint32_t i; float f; } u;
    u.i = (uint32_t)((int)w + 127) << 23;
    return u.f * (1.0f + t * (0.6958035f + t * (0.2249940f + t * 0.0792025f)));
}
static inline float mixf(float a, float b, float t) { return a + (b - a) * t; }
static inline V3 mix3(V3 a, V3 b, float t) { return a + (b - a) * t; }
static inline float smooth(float a, float b, float x) { float t = sat((x - a) / (b - a)); return t * t * (3 - 2 * t); }

// ---------------------------------------------------------------- noise
static inline float hashf(int x, int y, int z) {
    uint32_t h = (uint32_t)x * 374761393u + (uint32_t)y * 668265263u + (uint32_t)z * 2246822519u;
    h = (h ^ (h >> 13)) * 1274126177u;
    h ^= h >> 16;
    return (h & 0xffffff) * (1.0f / 16777216.0f);
}
static inline float vnoise(float x, float y, float z) {
    float fx = std::floor(x), fy = std::floor(y), fz = std::floor(z);
    int ix = (int)fx, iy = (int)fy, iz = (int)fz;
    float tx = x - fx, ty = y - fy, tz = z - fz;
    tx = tx * tx * (3 - 2 * tx);
    ty = ty * ty * (3 - 2 * ty);
    tz = tz * tz * (3 - 2 * tz);
    float a = mixf(hashf(ix, iy, iz), hashf(ix + 1, iy, iz), tx);
    float b = mixf(hashf(ix, iy + 1, iz), hashf(ix + 1, iy + 1, iz), tx);
    float c = mixf(hashf(ix, iy, iz + 1), hashf(ix + 1, iy, iz + 1), tx);
    float d = mixf(hashf(ix, iy + 1, iz + 1), hashf(ix + 1, iy + 1, iz + 1), tx);
    return mixf(mixf(a, b, ty), mixf(c, d, ty), tz);
}

// ---------------------------------------------------------------- materials
enum { M_WOOD = 0, M_PLASTER = 1, M_METAL = 2, M_PAINT = 3, M_MATTE = 4, M_CLEAR = 5, M_TEXTURED = 6, M_UNLIT = 7, M_SKIN = 8 };
static const int MSTRIDE = 40;

struct Frame {
    unsigned id;  // which call of render() this is
    int W, H, SS;
    int ntri;
    const float *P, *L, *N, *VC;
    const int *MAT, *OBJ, *FL;
    const float* MATS;
    const unsigned char* TEX;
    const int* TEXINFO;
    // camera
    V3 eye, cr, cu, cf;
    float fy, cx, cy;
    // light
    V3 sun, suncol, sky, ground;
    float soft, exposure, aoStrength;
    // walls of a room: line segments (x0, y0, x1, y1) where a tall wall meets the floor
    int nwall;
    float walls[32];
    // shadow map (heights cast along the sun onto z=0) and height map (seen from above)
    float sx0, sy0, sr;
    int SR;
    std::vector<float> smap, smax, smin, hmax;
    int CS, CH;
    float hx0, hy0, hsize;
    int HR;
    std::vector<float> hmap;
    std::vector<V3> lnormal;  // per-triangle normal in material space
};

struct GSample {
    int tri;
    float b1, b2, iz;
};

// ---------------------------------------------------------------- shadow and AO maps
template <class F>
static inline void rasterTri(float x0, float y0, float x1, float y1, float x2, float y2, int W, int H, F&& put) {
    float area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0);
    if (std::fabs(area) < 1e-9f) return;
    int minx = std::max(0, (int)std::floor(std::min({x0, x1, x2}) - 0.5f));
    int maxx = std::min(W - 1, (int)std::ceil(std::max({x0, x1, x2}) - 0.5f));
    int miny = std::max(0, (int)std::floor(std::min({y0, y1, y2}) - 0.5f));
    int maxy = std::min(H - 1, (int)std::ceil(std::max({y0, y1, y2}) - 0.5f));
    if (minx > maxx || miny > maxy) return;
    float inv = 1.0f / area;
    float a0 = -(y2 - y1) * inv, b0 = (x2 - x1) * inv;
    float a1 = -(y0 - y2) * inv, b1 = (x0 - x2) * inv;
    for (int y = miny; y <= maxy; y++) {
        float py = y + 0.5f, px = minx + 0.5f;
        float l0 = ((x2 - x1) * (py - y1) - (y2 - y1) * (px - x1)) * inv;
        float l1 = ((x0 - x2) * (py - y2) - (y0 - y2) * (px - x2)) * inv;
        for (int x = minx; x <= maxx; x++, l0 += a0, l1 += a1) {
            float l2 = 1.0f - l0 - l1;
            if (l0 >= -1e-6f && l1 >= -1e-6f && l2 >= -1e-6f) put(x, y, l0, l1, l2);
        }
        (void)b0;
        (void)b1;
    }
}

static void buildMaps(Frame& f) {
    f.smap.assign((size_t)f.SR * f.SR, -1e9f);
    f.hmap.assign((size_t)f.HR * f.HR, 0.0f);
    float stex = f.SR / (2 * f.sr);
    float htex = f.HR / f.hsize;
    for (int t = 0; t < f.ntri; t++) {
        int fl = f.FL[t];
        V3 p[3] = {V3(f.P + t * 9), V3(f.P + t * 9 + 3), V3(f.P + t * 9 + 6)};
        if (!(fl & 1)) {
            float x[3], y[3];
            float kx = f.sun.x / f.sun.z, ky = f.sun.y / f.sun.z;
            for (int k = 0; k < 3; k++) {
                x[k] = (p[k].x - kx * p[k].z - f.sx0) * stex;
                y[k] = (p[k].y - ky * p[k].z - f.sy0) * stex;
            }
            rasterTri(x[0], y[0], x[1], y[1], x[2], y[2], f.SR, f.SR, [&](int px, int py, float l0, float l1, float l2) {
                float z = l0 * p[0].z + l1 * p[1].z + l2 * p[2].z;
                float& s = f.smap[(size_t)py * f.SR + px];
                if (z > s) s = z;
            });
        }
        if (!(fl & (4 | 32))) {
            float x[3], y[3];
            for (int k = 0; k < 3; k++) {
                x[k] = (p[k].x - f.hx0) * htex;
                y[k] = (p[k].y - f.hy0) * htex;
            }
            rasterTri(x[0], y[0], x[1], y[1], x[2], y[2], f.HR, f.HR, [&](int px, int py, float l0, float l1, float l2) {
                float z = l0 * p[0].z + l1 * p[1].z + l2 * p[2].z;
                float& s = f.hmap[(size_t)py * f.HR + px];
                if (z > s) s = z;
            });
        }
    }
}

// Max of a map over blocks, then over each block's neighbourhood.
static void coarseMax(const std::vector<float>& src, int R, int block, int spread, std::vector<float>& out, int& CR) {
    CR = R / block + 1;
    std::vector<float> m((size_t)CR * CR, -1e9f);
    for (int y = 0; y < R; y++) {
        const float* row = &src[(size_t)y * R];
        float* dst = &m[(size_t)(y / block) * CR];
        for (int x = 0; x < R; x++)
            if (row[x] > dst[x / block]) dst[x / block] = row[x];
    }
    std::vector<float> h = m;
    for (int y = 0; y < CR; y++)
        for (int x = 0; x < CR; x++)
            for (int k = -spread; k <= spread; k++) {
                int xx = x + k;
                if (xx >= 0 && xx < CR) h[(size_t)y * CR + x] = std::max(h[(size_t)y * CR + x], m[(size_t)y * CR + xx]);
            }
    out = h;
    for (int y = 0; y < CR; y++)
        for (int x = 0; x < CR; x++)
            for (int k = -spread; k <= spread; k++) {
                int yy = y + k;
                if (yy >= 0 && yy < CR) out[(size_t)y * CR + x] = std::max(out[(size_t)y * CR + x], h[(size_t)yy * CR + x]);
            }
}

// The same with the lowest value.
static void coarseMin(const std::vector<float>& src, int R, int block, int spread, std::vector<float>& out, int& CR) {
    CR = R / block + 1;
    std::vector<float> m((size_t)CR * CR, 1e9f);
    for (int y = 0; y < R; y++) {
        const float* row = &src[(size_t)y * R];
        float* dst = &m[(size_t)(y / block) * CR];
        for (int x = 0; x < R; x++)
            if (row[x] < dst[x / block]) dst[x / block] = row[x];
    }
    std::vector<float> h = m;
    for (int y = 0; y < CR; y++)
        for (int x = 0; x < CR; x++)
            for (int k = -spread; k <= spread; k++) {
                int xx = x + k;
                if (xx >= 0 && xx < CR) h[(size_t)y * CR + x] = std::min(h[(size_t)y * CR + x], m[(size_t)y * CR + xx]);
            }
    out = h;
    for (int y = 0; y < CR; y++)
        for (int x = 0; x < CR; x++)
            for (int k = -spread; k <= spread; k++) {
                int yy = y + k;
                if (yy >= 0 && yy < CR) out[(size_t)y * CR + x] = std::min(out[(size_t)y * CR + x], h[(size_t)yy * CR + x]);
            }
}

static const float POISSON[24][2] = {
    {-0.613f, 0.617f}, {0.170f, -0.040f}, {-0.299f, -0.791f}, {0.645f, 0.493f},  {-0.651f, -0.217f}, {0.421f, -0.684f},
    {0.021f, 0.793f},  {0.870f, -0.147f}, {-0.229f, 0.258f},  {-0.893f, 0.223f}, {0.254f, 0.392f},   {-0.102f, -0.411f},
    {0.530f, -0.261f}, {-0.466f, -0.518f}, {0.316f, 0.904f},  {-0.392f, 0.873f}, {0.801f, 0.198f},   {0.104f, -0.944f},
    {-0.811f, -0.530f}, {-0.503f, 0.118f}, {0.508f, 0.124f},  {0.716f, -0.588f}, {-0.141f, 0.556f},  {0.078f, 0.205f}};

static float SPIRAL[40][2];
static const bool spiralReady = [] {
    for (int i = 0; i < 40; i++) {
        SPIRAL[i][0] = std::cos(i * 2.399963f);
        SPIRAL[i][1] = std::sin(i * 2.399963f);
    }
    return true;
}();
static inline float smapAt(const Frame& f, int x, int y) {
    x = x < 0 ? 0 : (x >= f.SR ? f.SR - 1 : x);
    y = y < 0 ? 0 : (y >= f.SR ? f.SR - 1 : y);
    return f.smap[(size_t)y * f.SR + x];
}
static inline float cmpBilinear(const Frame& f, float x, float y, float ref) {
    x -= 0.5f;
    y -= 0.5f;
    float fx = std::floor(x), fy = std::floor(y);
    int ix = (int)fx, iy = (int)fy;
    float tx = x - fx, ty = y - fy;
    float a = smapAt(f, ix, iy) > ref ? 1.f : 0.f;
    float b = smapAt(f, ix + 1, iy) > ref ? 1.f : 0.f;
    float c = smapAt(f, ix, iy + 1) > ref ? 1.f : 0.f;
    float d = smapAt(f, ix + 1, iy + 1) > ref ? 1.f : 0.f;
    return mixf(mixf(a, b, tx), mixf(c, d, tx), ty);
}

static float shadowAt(const Frame& f, V3 p, V3 n) {
    float stex = f.SR / (2 * f.sr);
    float ndl = dot(n, f.sun);
    V3 q = p + n * 0.07f;
    float kx = f.sun.x / f.sun.z, ky = f.sun.y / f.sun.z;
    float x = (q.x - kx * q.z - f.sx0) * stex;
    float y = (q.y - ky * q.z - f.sy0) * stex;
    float ref = q.z + 0.04f + 0.10f * (1.0f - sat(ndl));
    int cx = (int)x / 16, cy = (int)y / 16;
    if (cx < 0 || cy < 0 || cx >= f.CS || cy >= f.CS || f.smax[(size_t)cy * f.CS + cx] <= ref) return 1.0f;
    if (f.smin[(size_t)cy * f.CS + cx] > ref) return 0.0f;  // deep shadow: no need to sample
    float search = 1.6f * stex;  // cm -> texels
    float bsum = 0;
    int bn = 0;
    for (int i = 0; i < 24; i += 2) {
        float s = smapAt(f, (int)(x + POISSON[i][0] * search), (int)(y + POISSON[i][1] * search));
        if (s > ref) {
            bsum += s - q.z;
            bn++;
        }
    }
    float centre = smapAt(f, (int)x, (int)y);
    if (bn == 0 && !(centre > ref)) return 1.0f;
    float dist = (bn ? bsum / bn : centre - q.z) / f.sun.z;
    float rad = clampf(dist * f.soft, 0.06f, 1.5f) * stex;
    // golden-angle spiral, turned per texel so wide penumbrae do not band
    float turn = 6.2832f * hashf((int)std::floor(x * 2.0f), (int)std::floor(y * 2.0f), 3);
    float cs = std::cos(turn), sn = std::sin(turn);
    float occ = 0;
    int ns = rad > 4.0f ? 40 : 20;
    for (int i = 0; i < ns; i++) {
        float rr = std::sqrt((i + 0.5f) / ns) * rad;
        float ox = SPIRAL[i * (40 / ns)][0], oy = SPIRAL[i * (40 / ns)][1];
        occ += cmpBilinear(f, x + (ox * cs - oy * sn) * rr, y + (ox * sn + oy * cs) * rr, ref);
    }
    return 1.0f - occ / ns;
}

static float occlusionAt(const Frame& f, V3 p, V3 n) {
    static const float DIRS[8][2] = {{1, 0}, {0.707f, 0.707f}, {0, 1}, {-0.707f, 0.707f},
                                     {-1, 0}, {-0.707f, -0.707f}, {0, -1}, {0.707f, -0.707f}};
    static const float RAD[5] = {0.14f, 0.34f, 0.75f, 1.6f, 3.2f};
    static const float WEIGHT[5] = {1.0f, 0.95f, 0.85f, 0.68f, 0.45f};
    float htex = f.HR / f.hsize;
    float ox = p.x + n.x * 0.16f, oy = p.y + n.y * 0.16f;
    {
        int cx = (int)((ox - f.hx0) * htex) / 16, cy = (int)((oy - f.hy0) * htex) / 16;
        if (cx >= 0 && cy >= 0 && cx < f.CH && cy < f.CH && f.hmax[(size_t)cy * f.CH + cx] <= p.z + 0.05f) return 1.0f;
    }
    float total = 0;
    for (int d = 0; d < 8; d++) {
        float best = 0;
        for (int k = 0; k < 5; k++) {
            float qx = (ox + DIRS[d][0] * RAD[k] - f.hx0) * htex - 0.5f;
            float qy = (oy + DIRS[d][1] * RAD[k] - f.hy0) * htex - 0.5f;
            int ix = (int)std::floor(qx), iy = (int)std::floor(qy);
            if (ix < 0 || iy < 0 || ix >= f.HR - 1 || iy >= f.HR - 1) continue;
            float tx = qx - ix, ty = qy - iy;
            const float* r0 = &f.hmap[(size_t)iy * f.HR + ix];
            const float* r1 = r0 + f.HR;
            float h = mixf(mixf(r0[0], r0[1], tx), mixf(r1[0], r1[1], tx), ty);
            float dh = h - p.z - 0.04f;
            if (dh <= 0) continue;
            float o = dh / (dh + RAD[k] * 0.8f) * WEIGHT[k] * (1.0f / (1.0f + dh * 0.12f));
            if (o > best) best = o;
        }
        total += best;
    }
    return 1.0f - f.aoStrength * total / 8.0f;
}

// Occlusion changes slowly across a surface, so a point right beside the last few computed ones reuses their value.
static float occlusionCached(const Frame& f, V3 p, V3 n) {
    struct Hit { V3 p, n; float v; unsigned frame; };
    static Hit cache[4096];
    float cell = 1.0f / (2.0f * f.hsize / f.HR + 0.04f);
    unsigned h = (unsigned)(int)std::floor(p.x * cell) * 73856093u ^ (unsigned)(int)std::floor(p.y * cell) * 19349663u ^
                 (unsigned)(int)std::floor(p.z * cell) * 83492791u;
    Hit& c = cache[h & 4095u];
    V3 d = p - c.p;
    if (c.frame == f.id && dot(d, d) < 1.0f / (cell * cell) && dot(n, c.n) > 0.985f) return c.v;
    c.p = p;
    c.n = n;
    c.frame = f.id;
    c.v = occlusionAt(f, p, n);
    return c.v;
}

// ---------------------------------------------------------------- shading
static inline V3 envColor(V3 r, float rough) {
    float t = sat(r.z * 0.5f + 0.5f);
    V3 base = mix3(V3(0.20f, 0.17f, 0.15f), V3(0.78f, 0.82f, 0.88f), smooth(0.38f, 0.95f, t));
    float d1 = dot(r, V3(-0.33f, 0.46f, 0.824f));
    float d2 = dot(r, V3(0.72f, -0.18f, 0.67f));
    float d3 = dot(r, V3(0.05f, -0.55f, 0.83f));
    float w = 0.015f + rough * 0.18f;
    base = base + V3(2.0f, 1.9f, 1.75f) * smooth(0.95f - w, 0.985f, d1);
    base = base + V3(0.55f, 0.6f, 0.7f) * smooth(0.90f - w, 0.975f, d2);
    base = base + V3(0.45f, 0.43f, 0.4f) * smooth(0.93f - w, 0.99f, d3);
    return base;
}

static inline float ggx(V3 n, V3 v, V3 l, float rough, float f0) {
    V3 h = norm(v + l);
    float nh = sat(dot(n, h)), nl = sat(dot(n, l)), nv = sat(dot(n, v)) + 1e-4f, vh = sat(dot(v, h));
    float a = rough * rough, a2 = a * a;
    float den = nh * nh * (a2 - 1) + 1;
    float D = a2 / (3.14159f * den * den + 1e-7f);
    float F = f0 + (1 - f0) * pow5(1 - vh);
    float k = a * 0.5f;
    float G = (nl / (nl * (1 - k) + k + 1e-6f)) * (nv / (nv * (1 - k) + k));
    return D * F * G / (4 * nv + 1e-4f);  // already multiplied by nl
}

static inline V3 texSample(const Frame& f, int idx, float u, float v, float& alpha) {
    int off = f.TEXINFO[idx * 3], w = f.TEXINFO[idx * 3 + 1], h = f.TEXINFO[idx * 3 + 2];
    u -= 0.5f;
    v -= 0.5f;
    if (u < -0.5f || v < -0.5f || u > w - 0.5f || v > h - 0.5f) {
        alpha = 0;
        return V3(0, 0, 0);
    }
    int x0 = (int)std::floor(u), y0 = (int)std::floor(v);
    float tx = u - x0, ty = v - y0;
    float acc[4] = {0, 0, 0, 0};
    for (int j = 0; j < 2; j++)
        for (int i = 0; i < 2; i++) {
            int x = std::min(std::max(x0 + i, 0), w - 1), y = std::min(std::max(y0 + j, 0), h - 1);
            const unsigned char* p = f.TEX + off + 4 * ((size_t)y * w + x);
            float wt = (i ? tx : 1 - tx) * (j ? ty : 1 - ty);
            float a = p[3] / 255.0f;
            for (int c = 0; c < 3; c++) {
                float s = p[c] / 255.0f;
                acc[c] += wt * a * s * s;  // approx sRGB -> linear, premultiplied
            }
            acc[3] += wt * a;
        }
    alpha = acc[3];
    if (acc[3] < 1e-5f) return V3(0, 0, 0);
    return V3(acc[0] / acc[3], acc[1] / acc[3], acc[2] / acc[3]);
}

// brightness ratio of a tiling grain map (128 = 1.0)
static inline float grain(const Frame& f, int idx, float u, float v) {
    int off = f.TEXINFO[idx * 3], w = f.TEXINFO[idx * 3 + 1], h = f.TEXINFO[idx * 3 + 2];
    u = (u - std::floor(u)) * w;
    v = (v - std::floor(v)) * h;
    int x0 = (int)u % w, y0 = (int)v % h, x1 = (x0 + 1) % w, y1 = (y0 + 1) % h;
    float tx = u - std::floor(u), ty = v - std::floor(v);
    auto at = [&](int x, int y) { return f.TEX[off + 4 * ((size_t)y * w + x)] / 128.0f; };
    return mixf(mixf(at(x0, y0), at(x1, y0), tx), mixf(at(x0, y1), at(x1, y1), tx), ty);
}

struct Surf {
    V3 p, l, n, ln;
    V3 vc;
    float va;
    int mat, obj, flags;
    float fp;  // pixel footprint in cm
};

// The soft shade a tall wall throws into its own corner: on the floor beside it and low on the wall.
static float roomAO(const Frame& f, V3 p, V3 n) {
    if (!f.nwall) return 1.0f;
    float best = 1e9f;
    for (int k = 0; k < f.nwall; k++) {
        const float* w = f.walls + 4 * k;
        float ax = w[2] - w[0], ay = w[3] - w[1];
        float t = sat(((p.x - w[0]) * ax + (p.y - w[1]) * ay) / (ax * ax + ay * ay + 1e-9f));
        float dx = p.x - w[0] - ax * t, dy = p.y - w[1] - ay * t;
        best = std::min(best, std::sqrt(dx * dx + dy * dy));
    }
    float z = std::max(p.z, 0.0f);
    if (std::fabs(n.z) < 0.4f && best < 0.5f)                       // the wall's own face
        return 1.0f - 0.34f * fexp(-z / 4.5f) - 0.06f * fexp(-z / 22.0f);
    return 1.0f - (0.30f * fexp(-best / 2.2f) + 0.14f * fexp(-best / 11.0f)) * fexp(-z / 6.0f);
}

static V3 shade(const Frame& f, const Surf& s, float* alphaOut) {
    const float* m = f.MATS + (size_t)s.mat * MSTRIDE;
    int type = (int)m[0];
    V3 A(m + 1), B(m + 4);
    V3 v = norm(f.eye - s.p);
    V3 n = s.n;
    if (dot(n, v) < 0 && type == M_CLEAR) n = n * -1.0f;
    float rough = m[13], f0 = m[14];
    V3 albedo = A;
    float metal = m[32];
    V3 metalTint = A;
    float alpha = 1.0f;
    float seed = m[30];
    float fp = s.fp;

    if (type == M_WOOD) {
        float u = s.l.x + seed * 13.17f, vv = s.l.y + seed * 3.31f, w = s.l.z;
        float spacing = m[7], warpAmt = m[8];
        float warp = (vnoise(u * 0.045f, vv * 0.28f, w * 0.28f) - 0.5f) * warpAmt +
                     (vnoise(u * 0.17f + 4.1f, vv * 0.9f, w * 0.9f) - 0.5f) * warpAmt * 0.22f;
        float dv = s.l.y - m[9] + warp, dw = w - m[10] + warp * 0.4f;
        float r = std::sqrt(dv * dv + dw * dw);
        float g = r / spacing + seed;
        float t = g - std::floor(g);
        float late = smooth(0.55f, 0.84f, t) * (1.0f - smooth(0.90f, 1.0f, t)) + 0.22f * smooth(0.0f, 0.7f, t);  // narrow, crisp latewood
        float ringFade = sat(1.4f - fp / spacing * 2.2f);
        late = mixf(0.35f, late, ringFade);
        albedo = mix3(A, B, late);
        float k1 = sat(1.3f - fp * 2.6f), k2 = sat(1.2f - fp * 8.0f);
        float f1 = vnoise(u * 0.11f, vv * 2.7f, w * 2.7f) - 0.5f;
        float f2 = vnoise(u * 0.42f + 7.0f, vv * 7.5f, w * 7.5f) - 0.5f;
        float fib = m[11];
        float mul = 1.0f + fib * (f1 * 0.55f * k1 + f2 * 0.30f * k2);
        mul *= 1.0f + (vnoise(u * 0.022f + 3.0f, vv * 0.16f, w * 0.16f) - 0.5f) * 0.26f;
        float pore = smooth(0.66f, 0.82f, vnoise(u * 1.5f, vv * 9.0f, w * 9.0f));
        mul *= 1.0f - pore * m[12] * k2;
        if (m[31] > 0.5f) {                       // grain from a photograph, 48 cm to one tile
            float g1 = grain(f, (int)m[31] - 1, (u + 3.0f * (vnoise(u * 0.03f, vv * 0.1f, w * 0.1f) - 0.5f)) / 48.0f,
                             (vv + warp * 0.6f + w * 0.8f) / 48.0f);
            mul *= 1.0f + (g1 - 1.0f) * m[33];
        }
        albedo = albedo * mul;
        bool endGrain = std::fabs(s.ln.x) > 0.6f;
        if (endGrain) {
            float dots = vnoise(u * 3.0f, vv * 6.0f, w * 6.0f);
            albedo = albedo * (0.70f + 0.22f * dots);
            rough = 0.6f;
        }
        int nin = (int)m[15];
        if (nin > 0) {
            float top = m[20], depth = m[19], hw = m[18];
            float cov = 0, groove = 0;
            if (w > top - depth - 1e-3f) {
                for (int k = 0; k < nin; k++) {
                    float d = std::fabs(s.l.y - m[16 + k]) - hw;
                    cov = std::max(cov, sat(0.5f - d / std::max(fp, 0.015f)));
                    groove = std::max(groove, sat(0.5f - (d - 0.055f) / std::max(fp, 0.015f)));
                }
            }
            albedo = albedo * (1.0f - 0.45f * (groove - cov > 0 ? groove - cov : 0));
            if (cov > 0) {
                V3 brass(m + 21);
                float brush = 0.9f + 0.2f * vnoise(u * 0.25f, vv * 30.0f, w * 30.0f);
                metalTint = brass * brush;
                albedo = mix3(albedo, brass * 0.35f, cov);
                metal = cov;
                rough = mixf(rough, 0.28f, cov);
            }
        }
    } else if (type == M_PLASTER) {
        float n1 = vnoise(s.l.x * 0.55f, s.l.y * 0.55f, s.l.z * 0.55f) - 0.5f;
        float n2 = vnoise(s.l.x * 4.0f, s.l.y * 4.0f, s.l.z * 4.0f) - 0.5f;
        float n3 = vnoise(s.l.x * 0.09f + 9.0f, s.l.y * 0.09f, s.l.z * 0.09f) - 0.5f;
        albedo = A * (1.0f + n1 * m[11] + n2 * m[12] * sat(1.2f - fp * 4.0f) + n3 * m[11] * 1.2f);
    } else if (type == M_METAL) {
        float brush = 0.86f + 0.28f * vnoise(s.l.x * 0.3f, s.l.y * 24.0f, s.l.z * 24.0f);
        metalTint = A * brush;
        albedo = A * 0.3f;
        metal = 1.0f;
    } else if (type == M_TEXTURED) {
        int tex = (int)m[25];
        float ta = 0;
        V3 tc = texSample(f, tex, (s.l.x - m[26]) * m[28], (s.l.y - m[27]) * m[29], ta);
        if (std::fabs(s.ln.z) < 0.6f) ta = 0;
        albedo = mix3(A, tc, ta);
    } else if (type == M_CLEAR) {
        int tex = (int)m[25];
        float ta = 0;
        V3 tc(0, 0, 0);
        if (tex >= 0 && std::fabs(s.ln.z) > 0.6f) tc = texSample(f, tex, (s.l.x - m[26]) * m[28], (s.l.y - m[27]) * m[29], ta);
        float nv = sat(dot(n, v));
        float fres = ((1 - nv) * (1 - nv) * (1 - nv));
        alpha = sat(m[24] + fres * 0.5f + (std::fabs(s.ln.z) < 0.6f ? 0.35f : 0.0f));
        V3 r = n * (2 * dot(n, v)) - v;
        V3 col = A * (dot(n, f.sun) > 0 ? 0.8f : 0.45f) + envColor(r, 0.1f) * 0.10f +
                 f.suncol * (ggx(n, v, f.sun, 0.12f, 0.06f));
        if (ta > 0) {
            col = mix3(col, tc * 0.55f, ta);
            alpha = mixf(alpha, 1.0f, ta);
        }
        if (alphaOut) *alphaOut = alpha;
        return col;
    } else if (type == M_UNLIT) {
        if (alphaOut) *alphaOut = 1;
        return A;
    } else if (type == M_SKIN) {
        float nail = sat(s.va * 1.4f - 0.2f);
        if ((int)m[25] >= 0) {                       // photographed skin: l.xy are texel coordinates
            float ta = 0;
            V3 tc = texSample(f, (int)m[25], s.l.x, s.l.y, ta);
            V3 base = tc * A * s.vc;
            base = mix3(base, base * V3(1.07f, 0.94f, 0.92f), nail);
            float ndl = dot(n, f.sun);
            float sh = 0.34f + 0.66f * shadowAt(f, s.p, n);
            float ao = 0.55f + 0.45f * occlusionCached(f, s.p, n);
            float wrap = sat((ndl + 0.40f) / 1.40f);
            float lit = std::max(ndl, 0.0f);
            V3 amb = mix3(f.ground, f.sky, n.z * 0.5f + 0.5f) * (0.45f + 0.55f * ao);
            V3 direct = f.suncol * (lit * sh);
            V3 sss = f.suncol * V3(1.0f, 0.26f, 0.14f) * (std::max(wrap - lit, 0.0f) * 0.26f + (1.0f - sh) * lit * 0.08f);
            float soft = sat((ndl + 0.75f) / 1.75f);                                // skin passes light round its edges
            V3 round = f.suncol * (std::max(soft * soft * 0.75f - lit, 0.0f) * 0.55f);
            V3 col = base * (amb + direct * 0.92f + sss + round + f.ground * 0.22f);   // fill from the lit bench
            float nv = sat(dot(n, v));
            V3 rr = n * (2 * dot(n, v)) - v;
            float rg = mixf(0.72f, 0.28f, nail), ff = mixf(0.018f, 0.040f, nail);
            float F = ff + (1 - ff) * pow5(1 - nv);
            col = col + envColor(rr, rg) * (F * (1 - rg) * (1 - rg) * ao * 0.9f) +
                  f.suncol * (ggx(n, v, f.sun, rg, ff) * sh * mixf(0.40f, 1.0f, nail));
            if (alphaOut) *alphaOut = 1;
            return col;
        }
        float n1 = vnoise(s.l.x * 1.3f, s.l.y * 1.3f, s.l.z * 1.3f) - 0.5f;
        float n2 = vnoise(s.l.x * 4.2f, s.l.y * 4.2f, s.l.z * 4.2f) - 0.5f;
        float n3 = vnoise(s.l.x * 0.55f + 5.0f, s.l.y * 0.55f, s.l.z * 0.55f) - 0.5f;
        float crease = smooth(0.55f, 0.75f, vnoise(s.l.x * 3.6f, s.l.y * 1.1f, s.l.z * 2.0f));
        V3 base = s.vc * (1.0f + (n1 * 0.10f + n2 * 0.09f * sat(1.2f - fp * 6.0f)) * (1.0f - nail));
        base = base * V3(1.0f + n3 * 0.10f, 1.0f - n3 * 0.04f, 1.0f - n3 * 0.06f);
        base = base * (1.0f - 0.07f * crease * (1.0f - nail));
        float ndl = dot(n, f.sun);
        float sh = shadowAt(f, s.p, n);
        float ao = occlusionCached(f, s.p, n);
        float wrap = sat((ndl + 0.45f) / 1.45f);
        float lit = std::max(ndl, 0.0f);
        V3 amb = mix3(f.ground, f.sky, n.z * 0.5f + 0.5f) * (0.25f + 0.75f * ao);
        V3 direct = f.suncol * (lit * sh);
        V3 sss = f.suncol * V3(1.0f, 0.30f, 0.20f) * (std::max(wrap - lit, 0.0f) * 0.42f + (1.0f - sh) * lit * 0.14f);
        V3 col = base * (amb * V3(1.04f, 0.97f, 0.95f) + direct * 0.92f + sss);
        float nv = sat(dot(n, v));
        V3 rr = n * (2 * dot(n, v)) - v;
        float rg = mixf(0.46f, 0.16f, nail), ff = mixf(0.030f, 0.055f, nail);
        float F = ff + (1 - ff) * pow5(1 - nv);
        col = col + envColor(rr, rg) * (F * (1 - rg) * (1 - rg) * ao * 0.8f) + f.suncol * (ggx(n, v, f.sun, rg, ff) * sh);
        if (alphaOut) *alphaOut = 1;
        return col;
    }

    float ndl = dot(n, f.sun);
    float sh = ndl > 0 ? shadowAt(f, s.p, n) : 0.0f;
    float ao = (s.flags & 4) ? 1.0f : occlusionCached(f, s.p, n);
    V3 amb = mix3(f.ground, f.sky, n.z * 0.5f + 0.5f) * ao;
    V3 direct = f.suncol * (std::max(ndl, 0.0f) * sh * (0.75f + 0.25f * ao));
    V3 col = albedo * (amb + direct);
    V3 r = n * (2 * dot(n, v)) - v;
    float nv = sat(dot(n, v));
    if (metal > 0) {
        V3 env = envColor(r, rough) * ao;
        V3 mc = metalTint * env * (0.55f + 0.45f * (0.4f + 0.6f * sh)) +
                metalTint * f.suncol * (ggx(n, v, f.sun, std::max(rough, 0.2f), 0.9f) * sh);
        col = mix3(col, mc, metal);
    } else if (f0 > 0) {
        float F = f0 + (1 - f0) * pow5(1 - nv);
        float gloss = sat(1.0f - rough);
        col = col + envColor(r, rough) * (F * gloss * gloss * ao) + f.suncol * (ggx(n, v, f.sun, rough, f0) * sh);
    }
    if (alphaOut) *alphaOut = alpha;
    return col;
}

// ---------------------------------------------------------------- main raster
struct CVert {
    V3 view;
    float b[3];
};

static void rasterCamera(const Frame& f, int t, std::vector<GSample>& gb, const std::vector<GSample>* occluder) {
    int W = f.W * f.SS, H = f.H * f.SS;
    CVert in[3], out[4];
    for (int k = 0; k < 3; k++) {
        V3 d = V3(f.P + t * 9 + k * 3) - f.eye;
        in[k].view = V3(dot(d, f.cr), dot(d, f.cu), dot(d, f.cf));
        in[k].b[0] = k == 0;
        in[k].b[1] = k == 1;
        in[k].b[2] = k == 2;
    }
    const float NEARZ = 2.0f;
    int n = 0;
    for (int k = 0; k < 3; k++) {
        const CVert &a = in[k], &b = in[(k + 1) % 3];
        bool ia = a.view.z >= NEARZ, ib = b.view.z >= NEARZ;
        if (ia) out[n++] = a;
        if (ia != ib) {
            float s = (NEARZ - a.view.z) / (b.view.z - a.view.z);
            CVert c;
            c.view = a.view + (b.view - a.view) * s;
            for (int i = 0; i < 3; i++) c.b[i] = a.b[i] + (b.b[i] - a.b[i]) * s;
            out[n++] = c;
        }
    }
    for (int k = 2; k < n; k++) {
        const CVert* v[3] = {&out[0], &out[k - 1], &out[k]};
        float x[3], y[3], iz[3];
        for (int i = 0; i < 3; i++) {
            iz[i] = 1.0f / v[i]->view.z;
            x[i] = (f.cx + f.fy * v[i]->view.x * iz[i]) * f.SS;
            y[i] = (f.cy - f.fy * v[i]->view.y * iz[i]) * f.SS;
        }
        rasterTri(x[0], y[0], x[1], y[1], x[2], y[2], W, H, [&](int px, int py, float l0, float l1, float l2) {
            float w = l0 * iz[0] + l1 * iz[1] + l2 * iz[2];
            size_t idx = (size_t)py * W + px;
            GSample& g = gb[idx];
            if (w <= g.iz) return;
            if (occluder && w <= (*occluder)[idx].iz) return;
            float a0 = l0 * iz[0] / w, a1 = l1 * iz[1] / w, a2 = l2 * iz[2] / w;
            g.iz = w;
            g.tri = t;
            g.b1 = a0 * v[0]->b[1] + a1 * v[1]->b[1] + a2 * v[2]->b[1];
            g.b2 = a0 * v[0]->b[2] + a1 * v[1]->b[2] + a2 * v[2]->b[2];
        });
    }
}

static inline void surfAt(const Frame& f, const GSample& g, Surf& s) {
    int t = g.tri;
    float b1 = g.b1, b2 = g.b2, b0 = 1 - b1 - b2;
    const float *p = f.P + t * 9, *l = f.L + t * 9, *n = f.N + t * 9;
    s.p = V3(b0 * p[0] + b1 * p[3] + b2 * p[6], b0 * p[1] + b1 * p[4] + b2 * p[7], b0 * p[2] + b1 * p[5] + b2 * p[8]);
    s.l = V3(b0 * l[0] + b1 * l[3] + b2 * l[6], b0 * l[1] + b1 * l[4] + b2 * l[7], b0 * l[2] + b1 * l[5] + b2 * l[8]);
    s.n = V3(b0 * n[0] + b1 * n[3] + b2 * n[6], b0 * n[1] + b1 * n[4] + b2 * n[7], b0 * n[2] + b1 * n[5] + b2 * n[8]);
    s.ln = f.lnormal[t];
    if (f.VC) {
        const float* c = f.VC + t * 12;
        s.vc = V3(b0 * c[0] + b1 * c[4] + b2 * c[8], b0 * c[1] + b1 * c[5] + b2 * c[9], b0 * c[2] + b1 * c[6] + b2 * c[10]);
        s.va = b0 * c[3] + b1 * c[7] + b2 * c[11];
    } else {
        s.vc = V3(1, 1, 1);
        s.va = 0;
    }
    s.mat = f.MAT[t];
    s.obj = f.OBJ[t];
    s.flags = f.FL[t];
}

static inline bool nearby(const V3& d) { return dot(d, d) < 64.0f; }

// Resolve one layer of samples for a pixel. Samples that lie on the same surface
// are shaded once, so edges stay smooth without shading every subsample.
static inline void resolvePixel(const Frame& f, const std::vector<GSample>& gb, int x, int y, V3* rgbOut, float* aOut) {
    int SS = f.SS, W = f.W * SS;
    Surf grp[16];
    int cnt[16];
    int ng = 0;
    bool uniform = false;
    {
        const GSample& first = gb[(size_t)(y * SS) * W + x * SS];
        uniform = first.tri >= 0;
        float b1 = 0, b2 = 0, iz = 0;
        for (int j = 0; j < SS && uniform; j++)
            for (int i = 0; i < SS; i++) {
                const GSample& g = gb[(size_t)(y * SS + j) * W + x * SS + i];
                if (g.tri != first.tri) {
                    uniform = false;
                    break;
                }
                b1 += g.b1;
                b2 += g.b2;
                iz += g.iz;
            }
        if (uniform) {
            float k = 1.0f / (SS * SS);
            GSample avg = {first.tri, b1 * k, b2 * k, iz * k};
            surfAt(f, avg, grp[0]);
            cnt[0] = 1;
            ng = 1;
        }
    }
    for (int j = 0; j < SS && !uniform; j++)
        for (int i = 0; i < SS; i++) {
            const GSample& g = gb[(size_t)(y * SS + j) * W + x * SS + i];
            if (g.tri < 0) continue;
            Surf s;
            surfAt(f, g, s);
            int k = 0;
            for (; k < ng; k++) {
                if (grp[k].mat == s.mat && grp[k].obj == s.obj &&
                    dot(norm(grp[k].n), norm(s.n)) > 0.995f &&
                    ((s.flags & 16) ? nearby(grp[k].l * (1.0f / cnt[k]) - s.l)            // not across a texture seam
                                    : std::fabs(dot(grp[k].l * (1.0f / cnt[k]) - s.l, s.ln)) < 0.02f))
                    break;
            }
            if (k == ng) {
                grp[ng] = s;
                cnt[ng] = 1;
                ng++;
            } else {
                grp[k].p = grp[k].p + s.p;
                grp[k].l = grp[k].l + s.l;
                grp[k].n = grp[k].n + s.n;
                grp[k].vc = grp[k].vc + s.vc;
                grp[k].va += s.va;
                cnt[k]++;
            }
        }
    V3 acc(0, 0, 0);
    float a = 0;
    float inv = 1.0f / (SS * SS);
    for (int k = 0; k < ng; k++) {
        Surf s = grp[k];
        float c = 1.0f / cnt[k];
        s.p = s.p * c;
        s.l = s.l * c;
        s.n = norm(s.n);
        s.vc = s.vc * c;
        s.va *= c;
        V3 toEye = f.eye - s.p;
        float dist = std::sqrt(dot(toEye, toEye));
        float nv = std::fabs(dot(s.n, toEye)) / (dist + 1e-6f);
        s.fp = dist / f.fy / std::max(nv, 0.45f);
        float alpha = 1;
        V3 col = shade(f, s, &alpha) * roomAO(f, s.p, s.n);
        float wt = (uniform ? 1.0f : cnt[k] * inv) * alpha;
        acc = acc + col * wt;
        a += wt;
    }
    *rgbOut = acc;
    *aOut = a;
}

extern "C" void render(int W, int H, int SS, int ntri, const float* P, const float* L, const float* N, const float* VC, const int* MAT,
                       const int* OBJ, const int* FL, const float* MATS, const float* CAM, const float* LIGHT,
                       const unsigned char* TEX, const int* TEXINFO, unsigned char* OUT, float* DEPTH) {
    Frame f;
    static unsigned calls = 0;
    f.id = ++calls;
    f.W = W;
    f.H = H;
    f.SS = SS;
    f.ntri = ntri;
    f.P = P;
    f.L = L;
    f.N = N;
    f.VC = VC;
    f.MAT = MAT;
    f.OBJ = OBJ;
    f.FL = FL;
    f.MATS = MATS;
    f.TEX = TEX;
    f.TEXINFO = TEXINFO;
    f.eye = V3(CAM);
    V3 target(CAM + 3), up(CAM + 6);
    float fovy = CAM[9];
    f.cf = norm(target - f.eye);
    f.cr = norm(cross(f.cf, up));
    f.cu = cross(f.cr, f.cf);
    f.fy = (H * 0.5f) / std::tan(fovy * 0.5f);
    f.cx = W * 0.5f + CAM[10];
    f.cy = H * 0.5f + CAM[11];
    f.sun = norm(V3(LIGHT));
    f.suncol = V3(LIGHT + 3);
    f.soft = LIGHT[6];
    f.sky = V3(LIGHT + 7);
    f.ground = V3(LIGHT + 10);
    V3 sc(LIGHT + 13);
    f.sr = LIGHT[16];
    f.exposure = LIGHT[17];
    f.aoStrength = LIGHT[18];
    f.nwall = std::min(8, (int)LIGHT[19]);
    for (int k = 0; k < 4 * f.nwall; k++) f.walls[k] = LIGHT[20 + k];
    f.sx0 = sc.x - f.sr;
    f.sy0 = sc.y - f.sr;
    f.SR = 2048;
    f.hsize = 2 * f.sr;
    f.hx0 = sc.x - f.sr;
    f.hy0 = sc.y - f.sr;
    f.HR = 1536;
    f.lnormal.resize(ntri);
    for (int t = 0; t < ntri; t++) {
        V3 a(L + t * 9), b(L + t * 9 + 3), c(L + t * 9 + 6);
        f.lnormal[t] = norm(cross(b - a, c - a));
    }
    buildMaps(f);
    {
        float stex = f.SR / (2 * f.sr), htex = f.HR / f.hsize;
        coarseMax(f.smap, f.SR, 16, (int)(1.7f * stex / 16) + 1, f.smax, f.CS);
        int cs;
        coarseMin(f.smap, f.SR, 16, (int)(1.7f * stex / 16) + 1, f.smin, cs);
        coarseMax(f.hmap, f.HR, 16, (int)(3.4f * htex / 16) + 1, f.hmax, f.CH);
    }

    int SW = W * SS, SH = H * SS;
    static std::vector<GSample> gb, tb;
    GSample empty = {-1, 0, 0, 0};
    gb.assign((size_t)SW * SH, empty);
    bool anyClear = false;
    for (int t = 0; t < ntri; t++) {
        if (FL[t] & 8) {
            anyClear = true;
            continue;
        }
        rasterCamera(f, t, gb, nullptr);
    }
    if (anyClear) {
        tb.assign((size_t)SW * SH, empty);
        for (int t = 0; t < ntri; t++)
            if (FL[t] & 8) rasterCamera(f, t, tb, &gb);
    }

    static float lut[4097];
    static float lutExp = -1;
    if (lutExp != f.exposure) {
        lutExp = f.exposure;
        for (int i = 0; i <= 4096; i++) {
            float x = i / 512.0f * f.exposure;
            float y = (x * (2.51f * x + 0.03f)) / (x * (2.43f * x + 0.59f) + 0.14f);
            lut[i] = 255.0f * std::pow(sat(y), 1.0f / 2.2f);
        }
    }
    V3 bg(0.62f, 0.6f, 0.57f);
    for (int y = 0; y < H; y++) {
        for (int x = 0; x < W; x++) {
            V3 col;
            float a;
            resolvePixel(f, gb, x, y, &col, &a);
            if (a < 0.999f) col = col + bg * (1 - a);
            if (anyClear) {
                bool hit = false;
                for (int j = 0; j < SS && !hit; j++)
                    for (int i = 0; i < SS; i++)
                        if (tb[(size_t)(y * SS + j) * SW + x * SS + i].tri >= 0) {
                            hit = true;
                            break;
                        }
                if (hit) {
                    V3 tc;
                    float ta;
                    resolvePixel(f, tb, x, y, &tc, &ta);
                    col = col * (1 - ta) + tc;
                }
            }
            if (DEPTH) {
                const GSample& g = gb[(size_t)(y * SS) * SW + x * SS];
                DEPTH[(size_t)y * W + x] = g.tri >= 0 ? 1.0f / g.iz : 1e6f;
            }
            float vx = (x + 0.5f) / W - 0.5f, vy = (y + 0.5f) / H - 0.5f;
            float vig = 1.0f - 0.16f * smooth(0.12f, 0.55f, vx * vx + vy * vy);
            float dith = hashf(x, y, 7) - 0.5f;
            unsigned char* o = OUT + 3 * ((size_t)y * W + x);
            const float c[3] = {col.x * vig, col.y * vig, col.z * vig};
            for (int k = 0; k < 3; k++) {
                float q = clampf(c[k] * 512.0f, 0.0f, 4095.0f);
                int i = (int)q;
                float v = lut[i] + (lut[i + 1] - lut[i]) * (q - i) + dith;
                o[k] = (unsigned char)clampf(v + 0.5f, 0.0f, 255.0f);
            }
        }
    }
}
