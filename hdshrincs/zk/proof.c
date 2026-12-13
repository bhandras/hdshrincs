/* Research code for libtalos_voleith f5cd17b2, EM-128s v3.
 * mode = depth 1..16 for secret membership, 0 for direct authorization.
 * Public input = optional 16-byte leaf, then count pairs of x || y.
 * Secret input = 16-byte leaf blind then depth side/sibling pairs, or a 16-byte key.
 * Public-key AES schedules are derived locally, never taken from the prover.
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "aes_d7_gf8_circuit.h"
#include "aes_gf8_circuit.h"
#include "gf8_proof.h"
#include "fiat_shamir.h"
#include "util.h"
#include <ichor/aes.h>

typedef voleith_gf8_circuit_t Circuit;
typedef gf8_wire_id Wire;
static const voleith_params_t *const params = &voleith_params_em_128s_v3;
enum { MAX_H = 16, MAX_N = 32, ENC = AES128_D7_GF8_ENC_STATE_BYTES,
       KS = AES128_GF8_KS_INVIN_BYTES };
static const uint8_t inner_key[16] = "hd-lab/root/v1!";

void compress128(const uint8_t *k, const uint8_t *v, uint8_t *out) {
    ichor_aes_ctx_t ctx;
    ichor_aes_key_expand(&ctx, k, 128);
    ichor_aes_encrypt(&ctx, out, v);
    for (int i = 0; i < 16; ++i) out[i] ^= v[i];
    voleith_secure_zero(&ctx, sizeof ctx);
}

/* The 16-byte key is public here. Only 80 bytes of state enter the witness. */
static void public_compress(Circuit *c, const uint8_t k[16],
                            const Wire in[16], Wire out[16]) {
    uint8_t aux[KS], expanded[11][16];
    Wire rk[11][16], cipher[16];
    aes128_gf8_expand_key_witness(k, aux, expanded);
    for (int r = 0; r <= 10; ++r)
        for (int i = 0; i < 16; ++i)
            rk[r][i] = voleith_gf8_add_const(c, expanded[r][i]);
    aes128_d7_gf8_encrypt_rk(c, rk, in, cipher);
    for (int i = 0; i < 16; ++i)
        out[i] = voleith_gf8_add_xor(c, cipher[i], in[i]);
}

static size_t wlen(size_t h, size_t n) {
    return (h ? 16 + ENC + h * (17 + KS + ENC) : 16 + ENC) + n * ENC;
}

/* The versioned statement binds the public input, including x, separately
 * from the prover randomness. Public AES keys are embedded as constants. */
static Circuit *relation(size_t h, size_t n, const uint8_t *input) {
    if (h > MAX_H || !n || n > MAX_N || (h && n != 1)) return NULL;
    Circuit *c = voleith_gf8_circuit_new();
    if (!c) return NULL;
    Wire root[16], bits[MAX_H];
    if (!h) {
        Wire secret[16];
        for (int i = 0; i < 16; ++i) secret[i] = voleith_gf8_add_witness(c);
        public_compress(c, inner_key, secret, root);
    } else {
        /* Even disclosure of the entire public key set must not reveal
         * all leaves. Start each path with F_publicLeaf(privateBlind). */
        Wire blind[16];
        for (int i = 0; i < 16; ++i) blind[i] = voleith_gf8_add_witness(c);
        public_compress(c, input, blind, root);
        input += 16;
        for (size_t j = 0; j < h; ++j) {
            Wire left[16], right[16], tmp[16];
            Wire b = bits[j] = voleith_gf8_add_witness(c);
            voleith_gf8_assert_equal(c, b, voleith_gf8_add_square(c, b));
            for (int i = 0; i < 16; ++i) {
                Wire sib = voleith_gf8_add_witness(c);
                Wire diff = voleith_gf8_add_xor(c, root[i], sib);
                Wire swap = voleith_gf8_add_mul(c, diff, b);
                left[i] = voleith_gf8_add_xor(c, root[i], swap);
                right[i] = voleith_gf8_add_xor(c, sib, swap);
            }
            aes128_d7_gf8_circuit(c, left, right, tmp);
            for (int i = 0; i < 16; ++i)
                root[i] = voleith_gf8_add_xor(c, tmp[i], right[i]);
        }
        /* Bind one bit per byte, least-significant path bit first. */
        for (size_t j = 0; j < h; ++j)
            root[j] = voleith_gf8_add_xor(c, root[j], bits[j]);
    }
    for (size_t j = 0; j < n; ++j) {
        Wire y[16];
        public_compress(c, input + 32*j, root, y);
        for (int i = 0; i < 16; ++i)
            voleith_gf8_assert_equal(c, y[i], voleith_gf8_add_instance(c));
    }
    if (!voleith_gf8_circuit_ok(c) ||
        voleith_gf8_circuit_witness_byte_len(c) != wlen(h,n) ||
        voleith_gf8_circuit_instance_byte_len(c) != n*16) {
        voleith_gf8_circuit_free(c);
        return NULL;
    }
    return c;
}

static void trace_block(const uint8_t *key, uint8_t *v, uint8_t **w, int private) {
    uint8_t ks[KS], rk[11][16], ct[16];
    aes128_gf8_expand_key_witness(key, ks, rk);
    if (private) { memcpy(*w, ks, KS); *w += KS; }
    aes128_d7_gf8_encrypt_rk_witness(rk, v, *w, ct);
    *w += ENC;
    for (int i = 0; i < 16; ++i) v[i] ^= ct[i];
    voleith_secure_zero(ks, sizeof ks);
    voleith_secure_zero(rk, sizeof rk);
    voleith_secure_zero(ct, sizeof ct);
}

static void trace(size_t h, size_t n, const uint8_t *input,
                  const uint8_t *secret, uint8_t *w) {
    uint8_t v[16], left[16];
    if (!h) {
        memcpy(v, secret, 16);
        memcpy(w, secret, 16);
        w += 16;
        trace_block(inner_key, v, &w, 0);
    } else {
        memcpy(v, secret, 16);
        memcpy(w, secret, 16);
        w += 16;
        secret += 16;
        trace_block(input, v, &w, 0);
        input += 16;
        for (size_t j = 0; j < h; ++j) {
            const uint8_t *step = secret + 17*j;
            memcpy(w, step, 17);
            w += 17;
            memcpy(left, step[0] ? step+1 : v, 16);
            if (!step[0]) memcpy(v, step+1, 16);
            trace_block(left, v, &w, 1);
        }
        for (size_t j = 0; j < h; ++j) v[j] ^= secret[j*17];
    }
    for (size_t j = 0; j < n; ++j) {
        memcpy(left, v, 16);
        trace_block(input + 32*j, left, &w, 0);
    }
    voleith_secure_zero(v, sizeof v);
    voleith_secure_zero(left, sizeof left);
}

/* secret == NULL selects verification. Python validates the fixed widths. */
size_t run_relation(size_t h, size_t n, const uint8_t *input, const uint8_t *label,
                    const uint8_t *secret, const uint8_t *coins,
                    uint8_t *data, size_t length) {
    Circuit *c = relation(h, n, input);
    if (!c) return 0;
    uint8_t instance[(1 + MAX_N) * 16];
    for (size_t j = 0; j < n; ++j)
        memcpy(instance + j*16, input + (h ? 16 : 0) + 32*j + 16, 16);
    size_t ilen = n*16;
    if (!secret) {
        voleith_proof_t proof = {.data=data, .len=length};
        int ok = !voleith_gf8_verify_v2(&proof, params, c, instance, ilen, label, 32);
        voleith_gf8_circuit_free(c);
        return ok;
    }
    size_t len = voleith_gf8_commit_blob_size(params, c);
    uint8_t *blob = malloc(len), *w = malloc(wlen(h,n));
    voleith_gf8_prover_commit_t *ctx = NULL;
    voleith_proof_t proof = {0};
    uint8_t challenge[VOLEITH_CHALL1_BYTES_MAX];
    size_t written = 0;
    if (!blob || !w || !coins) goto done;
    trace(h,n,input,secret,w);
    if (voleith_gf8_prove_commit(&ctx, params, c, w, instance, coins, 32, blob)) goto done;
    voleith_transcript_t t;
    voleith_transcript_init(&t, params->lambda, VOLEITH_FS_H2_1);
    voleith_transcript_absorb(&t, label, 32);
    voleith_transcript_absorb(&t, instance, ilen);
    voleith_transcript_absorb(&t, blob, len);
    voleith_transcript_squeeze(&t, challenge, voleith_chall1_bytes_crt(params->lambda));
    voleith_transcript_clear(&t);
    if (voleith_gf8_prove_respond(&proof, ctx, c, w, instance, challenge)) goto done;
    if (proof.len <= length) {
        memcpy(data, proof.data, proof.len);
        written = proof.len;
    }
done:
    if (w) voleith_secure_zero(w, wlen(h,n));
    free(blob);
    free(w);
    voleith_proof_free(&proof);
    voleith_gf8_prover_commit_free(ctx);
    voleith_gf8_circuit_free(c);
    return written;
}
