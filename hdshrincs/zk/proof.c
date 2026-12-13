/* Fallback relation on libtalos_voleith f5cd17b2, EM-128s v3. Research code.
 *
 * Public: n pairs x_j || y_j.  Secret: the 16-byte authority a.
 *   R   = AES_inner(a) ^ a
 *   y_j = AES_{x_j}(R) ^ R          for every j
 * Every AES key is public, so key schedules are constants, not witness.
 *
 * Witness, 96 + 64n bytes:
 *   a (16), the five even-round states of the inner AES (80),
 *   then the round 2, 4, 6, 8 states of each outer AES (64 each).
 *
 * The inner AES commits its round-10 state because R is secret and feeds the
 * outer blocks. An outer AES does not: its ciphertext is y_j ^ R, which is
 * affine in a public value and in wires already committed. Its last round
 * pair is checked against that expression, as FAEST does for a public
 * output. That is 16 witness bytes less per outer block than the library's
 * composable gadget.
 *
 * The library's 48-byte proof header is a function of the circuit and the
 * parameter set. The verifier rebuilds it, so it is not sent.
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "aes_d7_gf8_circuit.h"
#include "aes_gf8_circuit.h"
#include "gf8_proof.h"
#include "proof_header.h"
#include "gf8_circuit_fingerprint.h"
#include "params_fingerprint.h"
#include "fiat_shamir.h"
#include "util.h"
#include <ichor/aes.h>

typedef voleith_gf8_circuit_t Circuit;
typedef gf8_wire_id Wire;
static const voleith_params_t *const params = &voleith_params_em_128s_v3;
enum { MAX_N = 32, KS = AES128_GF8_KS_INVIN_BYTES,
       INNER_STATES = AES128_D7_GF8_ENC_STATE_BYTES, OUTER_STATES = 64,
       HDR = VOLEITH_PROOF_HEADER_BYTES };
static const uint8_t inner_key[16] = "hd-lab/root/v1!";
/* Multiplication by 0x02 in the AES field as a GF(2) matrix, row-major. */
static const uint8_t xtime[8] = {0x80, 0x81, 0x02, 0x84, 0x88, 0x10, 0x20, 0x40};

void compress128(const uint8_t *k, const uint8_t *v, uint8_t *out) {
    ichor_aes_ctx_t ctx;
    ichor_aes_key_expand(&ctx, k, 128);
    ichor_aes_encrypt(&ctx, out, v);
    for (int i = 0; i < 16; ++i) out[i] ^= v[i];
    voleith_secure_zero(&ctx, sizeof ctx);
}

static size_t wlen(size_t n) { return 16 + INNER_STATES + n * OUTER_STATES; }

static void round_keys(Circuit *c, const uint8_t k[16], Wire rk[11][16]) {
    uint8_t aux[KS], expanded[11][16];
    aes128_gf8_expand_key_witness(k, aux, expanded);
    for (int r = 0; r <= 10; ++r)
        for (int i = 0; i < 16; ++i)
            rk[r][i] = voleith_gf8_add_const(c, expanded[r][i]);
}

static Wire xor3(Circuit *c, Wire a, Wire b, Wire d) {
    return voleith_gf8_add_xor(c, voleith_gf8_add_xor(c, a, b), d);
}

/* AES MixColumns on wires. Linear, so it costs nothing in the proof. */
static void mix_columns(Circuit *c, Wire s[16]) {
    for (int col = 0; col < 4; ++col) {
        Wire a[4], x[4];
        for (int i = 0; i < 4; ++i) {
            a[i] = s[4*col + i];
            x[i] = voleith_gf8_add_linear_map(c, a[i], xtime);
        }
        for (int i = 0; i < 4; ++i) {       /* 2a_i + 3a_{i+1} + a_{i+2} + a_{i+3} */
            Wire t = xor3(c, x[i], x[(i+1) & 3], a[(i+1) & 3]);
            s[4*col + i] = xor3(c, t, a[(i+2) & 3], a[(i+3) & 3]);
        }
    }
}

/* R = AES_inner(a) ^ a, with a committed round-10 state. */
static void inner_block(Circuit *c, const Wire a[16], Wire root[16]) {
    Wire rk[11][16], cipher[16];
    round_keys(c, inner_key, rk);
    aes128_d7_gf8_encrypt_rk(c, rk, a, cipher);
    for (int i = 0; i < 16; ++i)
        root[i] = voleith_gf8_add_xor(c, cipher[i], a[i]);
}

/* Assert y = AES_x(root) ^ root for a public y. Four committed states. */
static void outer_block(Circuit *c, const uint8_t x[16], const Wire root[16]) {
    Wire rk[11][16], state[16], y[16];
    round_keys(c, x, rk);
    for (int i = 0; i < 16; ++i) {
        y[i] = voleith_gf8_add_instance(c);
        state[i] = voleith_gf8_add_xor(c, root[i], rk[0][i]);
    }
    for (int pair = 0; pair < 5; ++pair) {
        Wire even[16];      /* post-ShiftRows state of round 2*pair + 2 */
        for (int i = 0; i < 16; ++i)
            even[i] = pair < 4 ? voleith_gf8_add_witness(c)
                               : xor3(c, y[i], root[i], rk[10][i]);
        voleith_gf8_assert_aes_d7_roundpair(c, state, even, rk[2*pair + 1], 16);
        if (pair == 4) break;
        mix_columns(c, even);
        for (int i = 0; i < 16; ++i)
            state[i] = voleith_gf8_add_xor(c, even[i], rk[2*pair + 2][i]);
    }
}

static Circuit *relation(size_t n, const uint8_t *input) {
    if (!n || n > MAX_N) return NULL;
    Circuit *c = voleith_gf8_circuit_new();
    if (!c) return NULL;
    Wire a[16], root[16];
    for (int i = 0; i < 16; ++i) a[i] = voleith_gf8_add_witness(c);
    inner_block(c, a, root);
    for (size_t j = 0; j < n; ++j) outer_block(c, input + 32*j, root);
    if (!voleith_gf8_circuit_ok(c) ||
        voleith_gf8_circuit_witness_byte_len(c) != wlen(n) ||
        voleith_gf8_circuit_instance_byte_len(c) != n*16) {
        voleith_gf8_circuit_free(c);
        return NULL;
    }
    return c;
}

static void trace(size_t n, const uint8_t *input, const uint8_t *a, uint8_t *w) {
    uint8_t ks[KS], rk[11][16], root[16], ct[16], states[INNER_STATES];
    memcpy(w, a, 16);
    w += 16;
    aes128_gf8_expand_key_witness(inner_key, ks, rk);
    aes128_d7_gf8_encrypt_rk_witness(rk, a, w, ct);
    w += INNER_STATES;
    for (int i = 0; i < 16; ++i) root[i] = ct[i] ^ a[i];
    for (size_t j = 0; j < n; ++j) {
        aes128_gf8_expand_key_witness(input + 32*j, ks, rk);
        aes128_d7_gf8_encrypt_rk_witness(rk, root, states, ct);
        memcpy(w, states, OUTER_STATES);
        w += OUTER_STATES;
    }
    voleith_secure_zero(rk, sizeof rk);
    voleith_secure_zero(root, sizeof root);
    voleith_secure_zero(ct, sizeof ct);
    voleith_secure_zero(states, sizeof states);
}

static void instance_of(size_t n, const uint8_t *input, uint8_t *instance) {
    for (size_t j = 0; j < n; ++j) memcpy(instance + j*16, input + 32*j + 16, 16);
}

static int header(const Circuit *c, uint8_t out[HDR]) {
    voleith_proof_header_t h;
    size_t len = HDR;
    memset(&h, 0, sizeof h);
    h.magic[0] = VOLEITH_PROOF_MAGIC_0;
    h.magic[1] = VOLEITH_PROOF_MAGIC_1;
    h.magic[2] = VOLEITH_PROOF_MAGIC_2;
    h.magic[3] = VOLEITH_PROOF_MAGIC_3;
    h.format_version = VOLEITH_PROOF_FORMAT_VERSION;
    h.fs_kind = (uint8_t)params->fs_kind;
    h.bavc_kind = (uint8_t)params->bavc_kind;
    h.param_set_id = (uint8_t)VOLEITH_PARAM_EM_128S;
    h.reserved[0] = (uint8_t)params->vole_kind;
    if (voleith_gf8_circuit_fingerprint(c, h.circuit_fp) ||
        voleith_params_fingerprint(params, h.params_fp)) return -1;
    return voleith_proof_header_serialize(out, &len, &h);
}

/* secret == NULL selects verification. Returns proof bytes written, or 1 for
 * an accepted proof, or 0. Python validates the fixed widths. */
size_t run_relation(size_t n, const uint8_t *input, const uint8_t *label,
                    const uint8_t *secret, const uint8_t *coins,
                    uint8_t *data, size_t length) {
    Circuit *c = relation(n, input);
    if (!c) return 0;
    uint8_t instance[MAX_N * 16], head[HDR];
    size_t ilen = n*16, written = 0;
    instance_of(n, input, instance);
    if (header(c, head)) { voleith_gf8_circuit_free(c); return 0; }
    if (!secret) {
        uint8_t *full = malloc(HDR + length);
        int ok = 0;
        if (full) {
            memcpy(full, head, HDR);
            memcpy(full + HDR, data, length);
            voleith_proof_t proof = {.data=full, .len=HDR + length};
            ok = !voleith_gf8_verify_v2(&proof, params, c, instance, ilen, label, 32);
        }
        free(full);
        voleith_gf8_circuit_free(c);
        return ok;
    }
    size_t len = voleith_gf8_commit_blob_size(params, c);
    uint8_t *blob = malloc(len), *w = malloc(wlen(n));
    voleith_gf8_prover_commit_t *ctx = NULL;
    voleith_proof_t proof = {0};
    uint8_t challenge[VOLEITH_CHALL1_BYTES_MAX];
    if (!blob || !w || !coins) goto done;
    trace(n, input, secret, w);
    if (voleith_gf8_prove_commit(&ctx, params, c, w, instance, coins, 32, blob)) goto done;
    voleith_transcript_t t;
    voleith_transcript_init(&t, params->lambda, VOLEITH_FS_H2_1);
    voleith_transcript_absorb(&t, label, 32);
    voleith_transcript_absorb(&t, instance, ilen);
    voleith_transcript_absorb(&t, blob, len);
    voleith_transcript_squeeze(&t, challenge, voleith_chall1_bytes_crt(params->lambda));
    voleith_transcript_clear(&t);
    if (voleith_gf8_prove_respond(&proof, ctx, c, w, instance, challenge)) goto done;
    /* Refuse to emit a proof whose header the verifier would not rebuild. */
    if (proof.len > HDR && !memcmp(proof.data, head, HDR) && proof.len - HDR <= length) {
        memcpy(data, proof.data + HDR, proof.len - HDR);
        written = proof.len - HDR;
    }
done:
    if (w) voleith_secure_zero(w, wlen(n));
    free(blob);
    free(w);
    voleith_proof_free(&proof);
    voleith_gf8_prover_commit_free(ctx);
    voleith_gf8_circuit_free(c);
    return written;
}

/* Test hook for the constraint system, independent of the prover.
 * Builds the honest assignment for (input, secret), then tries every
 * single-byte change of the witness and of the public y values.
 * Returns how many changed assignments still satisfy all constraints.
 * 0 is the only good answer. -1: the honest assignment itself fails. */
long tamper_survivors(size_t n, const uint8_t *input, const uint8_t *secret) {
    Circuit *c = relation(n, input);
    if (!c) return -1;
    size_t wl = wlen(n), il = n*16;
    uint8_t instance[MAX_N * 16];
    uint8_t *w = malloc(wl), *vals = malloc(voleith_gf8_circuit_wire_count(c));
    long survivors = -1;
    if (!w || !vals) goto done;
    trace(n, input, secret, w);
    instance_of(n, input, instance);
    if (voleith_gf8_circuit_eval(c, w, instance, vals) != 1) goto done;
    survivors = 0;
    for (size_t p = 0; p < wl + il; ++p) {
        uint8_t *byte = p < wl ? w + p : instance + (p - wl);
        for (int delta = 1; delta < 256; ++delta) {
            *byte ^= (uint8_t)delta;
            survivors += voleith_gf8_circuit_eval(c, w, instance, vals) == 1;
            *byte ^= (uint8_t)delta;
        }
    }
done:
    if (w) voleith_secure_zero(w, wl);
    free(w);
    free(vals);
    voleith_gf8_circuit_free(c);
    return survivors;
}
