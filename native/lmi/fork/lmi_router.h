/* Original LMI integration code for the pgvector v0.8.7 research overlay.
 * Format LMI1: d, h and b are little-endian uint32. Four row-major little-
 * endian IEEE float32 arrays follow: W1[h,d], bias1[h], W2[b,h], bias2[b].
 * Routing uses pgvector cosine-normalized values in every learned format.
 */
#ifndef LMI_ROUTER_H
#define LMI_ROUTER_H

#include <math.h>

#include "common/cryptohash.h"
#include "common/sha2.h"
#include "executor/spi.h"
#include "halfvec.h"
#include "halfutils.h"
#include "miscadmin.h"
#include "portability/instr_time.h"
#include "utils/builtins.h"
#include "storage/bufmgr.h"
#include "utils/rel.h"

#define LMI_META_VERSION 3
#define LMI_MAX_BYTES (64 * 1024 * 1024)

/* One block per chunk. No list page points to a model page. */
#define LMI_CHUNK (BLCKSZ - MAXALIGN(SizeOfPageHeaderData) - MAXALIGN(sizeof(IvfflatPageOpaqueData)))

typedef struct LmiMeta
{
    uint32 bytes;
    BlockNumber first;
    uint8 digest[PG_SHA256_DIGEST_LENGTH];
} LmiMeta;

typedef struct LmiModel
{
    int dims, hidden, buckets;
    bool half_input;
    bool cached;
    uint8 digest[PG_SHA256_DIGEST_LENGTH];
    Size bytes;
    unsigned char *raw;
    Size floats;        /* all of weights[], including the blocked copies */
    Size block1;        /* offsets of the blocked layers in weights[] */
    Size block2;
    float weights[FLEXIBLE_ARRAY_MEMBER];
} LmiModel;

/* Each layer is also stored in blocks of LMI_BLOCK output rows: the block's
 * biases, then its weights by input column. Scoring a block keeps one sum per
 * row and adds the terms in the original order, value = bias + w0*x0 + w1*x1
 * + ..., so every score is bit-identical to the row-by-row loop. Only rows
 * run side by side. Padding rows are zero and are never returned. */
#define LMI_BLOCK 32

static inline Size
LmiBlockedFloats(int rows, int cols)
{
    return (Size) ((rows + LMI_BLOCK - 1) / LMI_BLOCK) * LMI_BLOCK * (cols + 1);
}

static inline void
LmiBlockLayer(float *dst, const float *w, const float *bias, int rows, int cols)
{
    int blocks = (rows + LMI_BLOCK - 1) / LMI_BLOCK;

    memset(dst, 0, sizeof(float) * LmiBlockedFloats(rows, cols));
    for (int r = 0; r < rows; r++)
    {
        float *block = dst + (Size) (r / LMI_BLOCK) * LMI_BLOCK * (cols + 1);

        block[r % LMI_BLOCK] = bias ? bias[r] : 0;
        for (int c = 0; c < cols; c++)
            block[LMI_BLOCK + (Size) c * LMI_BLOCK + r % LMI_BLOCK] = w[(Size) r * cols + c];
    }
    (void) blocks;
}

/* fp-contract=off forbids fused multiply-add, as in the rest of the build. */
__attribute__((unused, noinline, target_clones("avx2", "default"), optimize("O3", "fp-contract=off")))
static void
LmiBlockedLayer(const float *restrict blocked, int rows, int cols, const float *restrict x, float *restrict out)
{
    for (int first = 0; first < rows; first += LMI_BLOCK)
    {
        const float *block = blocked + (Size) (first / LMI_BLOCK) * LMI_BLOCK * (cols + 1);
        float sum[LMI_BLOCK];

        memcpy(sum, block, sizeof(sum));
        for (int c = 0; c < cols; c++)
        {
            const float *column = block + LMI_BLOCK + (Size) c * LMI_BLOCK;
            float value = x[c];

            for (int k = 0; k < LMI_BLOCK; k++)
                sum[k] += column[k] * value;
        }
        memcpy(out + first, sum, sizeof(float) * Min(LMI_BLOCK, rows - first));
    }
}

extern bytea *lmi_learned_options(Datum options, bool validate);
extern bytea *lmi_exact_options(Datum options, bool validate);
extern bytea *dli_learned_options(Datum options, bool validate);
extern int dli_probes;
extern int dli_temporal_budget;
extern bool dli_temporal_consolidate;
typedef enum DliTemporalAllocation
{
    DLI_ALLOC_MDN = 0,
    DLI_ALLOC_PROPORTIONAL
} DliTemporalAllocation;
extern int dli_temporal_allocation;
extern bool dli_trace;
extern int lmi_probes;
extern bool lmi_trace;
extern bool lmi_profile;
extern bool lmi_cache_model;
extern Datum l2_normalize(PG_FUNCTION_ARGS);
extern Datum halfvec_l2_normalize(PG_FUNCTION_ARGS);

static inline bool
DliIsIndex(Relation index)
{
    return index->rd_indam->amoptions == dli_learned_options;
}

static inline bool
DliTemporalOption(Relation index)
{
    const IvfflatOptions *options = (const IvfflatOptions *) index->rd_options;

    return DliIsIndex(index) && options != NULL && options->temporal;
}

static inline bool
LmiIsIndex(Relation index)
{
    return index->rd_indam->amoptions == lmi_learned_options ||
           index->rd_indam->amoptions == lmi_exact_options;
}

static inline bool
LmiModelIndex(Relation index)
{
    return LmiIsIndex(index) || DliIsIndex(index);
}

static inline bool
LmiExactScores(Relation index)
{
    /* DLI candidates use the same operator as the exact SQL oracle. */
    return index->rd_indam->amoptions == lmi_exact_options || DliIsIndex(index);
}

static inline uint32
LmiMetaVersion(Relation index)
{
    /* Format 5 reserves the final physical list for mutable inserts. */
    if (DliIsIndex(index))
        return 5;
    return LmiExactScores(index) ? 4 : LMI_META_VERSION;
}

/* Disabled by default. A NOTICE is emitted only after the timed stage and
 * outside model-page locks. Collect profiles separately from latency runs. */
static inline void
LmiTimerStart(instr_time *timer)
{
    if (lmi_profile)
        INSTR_TIME_SET_CURRENT(*timer);
}

static inline void
LmiTimerLog(const instr_time *timer, const char *phase)
{
    if (lmi_profile)
    {
        instr_time now;
        INSTR_TIME_SET_CURRENT(now);
        INSTR_TIME_SUBTRACT(now, *timer);
        elog(NOTICE, "LMI phase %s ms=%.6f", phase, INSTR_TIME_GET_MILLISEC(now));
    }
}

static inline uint32
LmiReadU32(const unsigned char *raw)
{
    return (uint32) raw[0] | (uint32) raw[1] << 8 |
           (uint32) raw[2] << 16 | (uint32) raw[3] << 24;
}

static inline LmiModel *
LmiDecode(unsigned char *raw, Size len, int dims, int buckets)
{
    Size count;
    uint32 d, h, b;
    LmiModel *model;
    pg_cryptohash_ctx *sha;
    int failed;
    instr_time timer;

    if (len < 16 || len > LMI_MAX_BYTES)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("invalid LMI model length")));
    d = LmiReadU32(raw + 4);
    h = LmiReadU32(raw + 8);
    b = LmiReadU32(raw + 12);
    if (memcmp(raw, "LMI1", 4) || d < 1 || d > 2000 || h < 1 || h > 2048 ||
        b < 1 || b > IVFFLAT_MAX_LISTS)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("invalid LMI1 model header")));
    if (d != dims || b != buckets)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("LMI model dimensions or bucket count do not match index")));
    count = (Size) h * (d + 1) + (Size) b * (h + 1);
    if (len != 16 + count * 4)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("invalid LMI model tensor length")));

    LmiTimerStart(&timer);
    model = palloc(offsetof(LmiModel, weights) +
                   (count + LmiBlockedFloats(h, d) + LmiBlockedFloats(b, h)) * sizeof(float));
    model->floats = count + LmiBlockedFloats(h, d) + LmiBlockedFloats(b, h);
    model->block1 = count;
    model->block2 = count + LmiBlockedFloats(h, d);
    model->half_input = false;
    model->cached = false;
    model->dims = d;
    model->hidden = h;
    model->buckets = b;
    model->bytes = len;
    model->raw = raw;
    for (Size i = 0; i < count; i++)
    {
        uint32 bits = LmiReadU32(raw + 16 + 4 * i);
        memcpy(&model->weights[i], &bits, sizeof(bits));
        if (!isfinite(model->weights[i]))
            ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("nonfinite LMI model weight")));
    }
    LmiBlockLayer(model->weights + model->block1, model->weights, model->weights + (Size) h * d, h, d);
    LmiBlockLayer(model->weights + model->block2, model->weights + (Size) h * (d + 1),
                  model->weights + (Size) h * (d + 1) + (Size) b * h, b, h);
    LmiTimerLog(&timer, "decode");
    LmiTimerStart(&timer);
    sha = pg_cryptohash_create(PG_SHA256);
    failed = pg_cryptohash_init(sha) || pg_cryptohash_update(sha, raw, len) ||
             pg_cryptohash_final(sha, model->digest, sizeof(model->digest));
    pg_cryptohash_free(sha);
    LmiTimerLog(&timer, "sha256");
    if (failed)
        elog(ERROR, "could not hash LMI model");
    return model;
}

/* Check function identity, not a catalog type name or the presence of a
 * generic type-support proc. Bit or future type support must fail closed. */
static inline bool
LmiHalfInput(const IvfflatTypeInfo *type)
{
    if (type->normalize == halfvec_l2_normalize)
        return true;
    if (type->normalize != l2_normalize)
        ereport(ERROR, (errcode(ERRCODE_FEATURE_NOT_SUPPORTED),
                       errmsg("LMI requires the vector or halfvec cosine type")));
    return false;
}

static inline LmiModel *
LmiImport(Relation index, int dims, int buckets)
{
    IvfflatOptions *opts = (IvfflatOptions *) index->rd_options;
    Oid argtype = TEXTOID;
    Datum name, value;
    bool isnull;
    bytea *data;
    Size bytes;
    unsigned char *raw;
    MemoryContext caller = CurrentMemoryContext;

    if (!LmiModelIndex(index))
        return NULL;
    if (!opts || !opts->model_offset)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("learned LMI requires a model name")));
    name = CStringGetTextDatum((char *) opts + opts->model_offset);
    if (SPI_connect() != SPI_OK_CONNECT)
        elog(ERROR, "could not connect to LMI model registry");
    /* Parameterized and schema qualified. SPI reads under the index build
     * role. A name never grants filesystem access. */
    if (SPI_execute_with_args("SELECT payload FROM lmi_research.models WHERE name=$1",
                              1, &argtype, &name, NULL, true, 1) != SPI_OK_SELECT ||
        SPI_processed != 1)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("LMI model name was not found")));
    value = SPI_getbinval(SPI_tuptable->vals[0], SPI_tuptable->tupdesc, 1, &isnull);
    if (isnull) elog(ERROR, "LMI model payload is NULL");
    data = DatumGetByteaPP(value);
    bytes = VARSIZE_ANY_EXHDR(data);
    if (bytes > LMI_MAX_BYTES) elog(ERROR, "LMI model exceeds storage limit");
    raw = MemoryContextAlloc(caller, bytes);
    memcpy(raw, VARDATA_ANY(data), bytes);
    SPI_finish();
    LmiModel *model = LmiDecode(raw, bytes, dims, buckets);

    model->half_input = LmiHalfInput(IvfflatGetTypeInfo(index));
    if (opts->digest_offset)
    {
        const char *expected = (char *) opts + opts->digest_offset;
        char actual[2 * PG_SHA256_DIGEST_LENGTH + 1];

        for (int i = 0; i < PG_SHA256_DIGEST_LENGTH; i++)
            snprintf(actual + 2*i, 3, "%02x", (unsigned int) model->digest[i]);
        if (strcmp(expected, actual))
            ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                           errmsg("LMI registry model does not match expected SHA-256")));
    }
    return model;
}

static inline LmiModel *
LmiLoad(Relation index, int dims, int buckets)
{
    Buffer buf = ReadBuffer(index, IVFFLAT_METAPAGE_BLKNO);
    Page page;
    IvfflatMetaPage meta;
    LmiMeta bound;
    unsigned char *raw;
    LmiModel *model;
    BlockNumber blocks = RelationGetNumberOfBlocks(index);
    bool valid;

    LockBuffer(buf, BUFFER_LOCK_SHARE);
    page = BufferGetPage(buf);
    meta = IvfflatPageGetMeta(page);
    valid = !PageIsNew(page) && meta->magicNumber == IVFFLAT_MAGIC_NUMBER &&
        meta->version == LmiMetaVersion(index) &&
        ((PageHeader) page)->pd_lower >= ((char *) (meta + 1) - (char *) page) + sizeof(bound);
    if (valid)
        memcpy(&bound, meta + 1, sizeof(bound));
    UnlockReleaseBuffer(buf);
    if (!valid || bound.bytes < 16 || bound.bytes > LMI_MAX_BYTES ||
        bound.first <= IVFFLAT_HEAD_BLKNO || bound.first >= blocks ||
        (bound.bytes + LMI_CHUNK - 1) / LMI_CHUNK > blocks - bound.first)
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("invalid LMI model metapage")));

    instr_time timer;
    LmiTimerStart(&timer);
    if (lmi_cache_model && index->rd_amcache != NULL)
    {
        LmiModel *cached = index->rd_amcache;

        if (cached->bytes == bound.bytes && cached->dims == dims &&
            cached->buckets == buckets &&
            memcmp(cached->digest, bound.digest, sizeof(bound.digest)) == 0)
        {
            if (lmi_profile)
                elog(NOTICE, "LMI model cache hit");
            return cached;
        }
    }

    raw = palloc(bound.bytes);
    for (Size offset = 0; offset < bound.bytes; offset += LMI_CHUNK)
    {
        Size n = Min(LMI_CHUNK, bound.bytes - offset);
        Buffer part = ReadBuffer(index, bound.first + offset / LMI_CHUNK);

        CHECK_FOR_INTERRUPTS();
        LockBuffer(part, BUFFER_LOCK_SHARE);
        page = BufferGetPage(part);
        if (PageIsNew(page) || ((PageHeader) page)->pd_lower != MAXALIGN(SizeOfPageHeaderData) + n)
            ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("invalid LMI model page length")));
        memcpy(raw + offset, PageGetContents(page), n);
        UnlockReleaseBuffer(part);
    }
    LmiTimerLog(&timer, "model_pages");
    model = LmiDecode(raw, bound.bytes, dims, buckets);
    if (memcmp(model->digest, bound.digest, sizeof(bound.digest)) != 0)
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("LMI model checksum mismatch")));
    pfree(raw);
    model->raw = NULL;
    model->half_input = LmiHalfInput(IvfflatGetTypeInfo(index));
    if (lmi_cache_model)
    {
        Size size = offsetof(LmiModel, weights) + sizeof(float) * model->floats;
        LmiModel *cached = MemoryContextAlloc(index->rd_indexcxt, size);

        /* One allocation with no pointers into the scan context.
         * PostgreSQL owns invalidation and the cache memory lifetime. */
        memcpy(cached, model, size);
        cached->cached = true;
        if (index->rd_amcache != NULL)
            pfree(index->rd_amcache);
        index->rd_amcache = cached;
        pfree(model);
        if (lmi_profile)
            elog(NOTICE, "LMI model cache miss");
        return cached;
    }
    return model;
}
static inline float *
LmiPredict(const LmiModel *model, Datum input)
{
    const float *coordinates;
    float *decoded = NULL;
    const float *w1 = model->weights;
    const float *b1 = w1 + model->hidden * model->dims;
    const float *w2 = b1 + model->hidden;
    const float *b2 = w2 + model->buckets * model->hidden;
    float *hidden = NULL;
    float *logits = palloc_array(float, model->buckets);

    if (model->half_input)
    {
        const HalfVector *half_value = (const HalfVector *) DatumGetPointer(input);

        /* pgvector has already normalized to half precision. Widen its
         * rounded coordinates exactly, once, for float32 model arithmetic. */
        decoded = palloc_array(float, model->dims);
        for (int i = 0; i < model->dims; i++)
            decoded[i] = HalfToFloat4(half_value->x[i]);
        coordinates = decoded;
    }
    else
        coordinates = ((const Vector *) DatumGetPointer(input))->x;

    /* The CLI-specific decoder represents a CLC1 router with hidden=0. */
    if (model->hidden == 0)
    {
        CHECK_FOR_INTERRUPTS();
        LmiBlockedLayer(model->weights + model->block2, model->buckets, model->dims, coordinates, logits);
        if (decoded != NULL)
            pfree(decoded);
        return logits;
    }
    hidden = palloc_array(float, model->hidden);
    CHECK_FOR_INTERRUPTS();
    LmiBlockedLayer(model->weights + model->block1, model->hidden, model->dims, coordinates, hidden);
    for (int i = 0; i < model->hidden; i++)
    {
        if (!isfinite(hidden[i])) elog(ERROR, "nonfinite LMI hidden activation");
        hidden[i] = Max(hidden[i], 0);
    }
    LmiBlockedLayer(model->weights + model->block2, model->buckets, model->hidden, hidden, logits);
    for (int i = 0; i < model->buckets; i++)
        if (!isfinite(logits[i])) elog(ERROR, "nonfinite LMI logit");
    (void) w1; (void) b1; (void) w2; (void) b2;
    if (decoded != NULL) pfree(decoded);
    pfree(hidden);
    return logits;
}

static inline int
LmiAssign(const LmiModel *model, Datum input)
{
    float *logits = LmiPredict(model, input);
    int best = 0;

    /* Strict comparison gives ties to the lowest bucket ordinal. */
    for (int i = 1; i < model->buckets; i++)
        if (logits[i] > logits[best])
            best = i;
    pfree(logits);
    return best;
}

typedef struct LmiRank { float logit; int bucket; } LmiRank;

static inline int
LmiRankCompare(const void *left, const void *right)
{
    const LmiRank *a = left, *b = right;
    if (a->logit != b->logit)
        return a->logit > b->logit ? -1 : 1;
    return a->bucket - b->bucket;
}

static inline int *
LmiRanks(const LmiModel *model, Datum input)
{
    instr_time timer;
    float *logits;

    LmiTimerStart(&timer);
    logits = LmiPredict(model, input);
    LmiTimerLog(&timer, "inference");
    LmiTimerStart(&timer);
    LmiRank *ordered = palloc_array(LmiRank, model->buckets);
    int *ranks = palloc_array(int, model->buckets);

    for (int i = 0; i < model->buckets; i++)
        ordered[i] = (LmiRank) {logits[i], i};
    qsort(ordered, model->buckets, sizeof(*ordered), LmiRankCompare);
    for (int i = 0; i < model->buckets; i++)
        ranks[ordered[i].bucket] = i;
    pfree(ordered);
    pfree(logits);
    LmiTimerLog(&timer, "bucket_rank");
    return ranks;
}
#endif
