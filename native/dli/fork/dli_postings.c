/* WAL-backed immutable halfvec posting chains for a temporal DLI component. */
#include "postgres.h"

#include "access/genam.h"
#include "access/generic_xlog.h"
#include "catalog/pg_type_d.h"
#include "common/sha2.h"
#include "fmgr.h"
#include "funcapi.h"
#include "miscadmin.h"
#include "port/pg_crc32c.h"
#include "utils/array.h"
#include "utils/lsyscache.h"
#include "utils/rel.h"
#include "utils/tuplestore.h"

#include "ivfflat.h"
#include "lmi_router.h"
#include "dli_postings.h"

#define DLI_POSTING_MAGIC 0x444c4950
#define DLI_POSTING_VERSION 1
#define DLI_PAYLOAD_START MAXALIGN(SizeOfPageHeaderData)

typedef struct DliPostingHeader
{
    uint32 magic;
    uint32 version;
    Oid owner;
    RelFileLocator locator;
    BlockNumber self;
    BlockNumber next;
    DliPostingKey key;
    uint16 dimensions;
    uint16 entries;
    pg_crc32c crc;
} DliPostingHeader;

static Size
PostingWidth(int dimensions)
{
    if (dimensions < 1 || dimensions > IVFFLAT_MAX_DIM)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                        errmsg("invalid DLI posting dimensions")));
    return sizeof(ItemPointerData) + sizeof(half) * dimensions;
}

static pg_crc32c
PostingChecksum(const DliPostingHeader *header, const char *payload, Size bytes)
{
    pg_crc32c crc;

    INIT_CRC32C(crc);
    COMP_CRC32C(crc, header, offsetof(DliPostingHeader, crc));
    COMP_CRC32C(crc, payload, bytes);
    FIN_CRC32C(crc);
    return crc;
}

static bool
MatchesKey(const DliPostingKey *left, const DliPostingKey *right)
{
    return left->component == right->component && left->bucket == right->bucket &&
        memcmp(left->model, right->model, sizeof(left->model)) == 0;
}

static bool
ValidTid(const ItemPointerData *value)
{
    ItemPointerData tid = *value;

    return ItemPointerIsValid(&tid) &&
        BlockNumberIsValid(ItemPointerGetBlockNumberNoCheck(&tid)) &&
        ItemPointerGetOffsetNumberNoCheck(&tid) <= MaxOffsetNumber;
}

BlockNumber
DliSealPostings(Relation index, const DliPostingKey *key, int dimensions,
                const DliPostingInput *input, int count)
{
    Size width = PostingWidth(dimensions);
    int pageCapacity = (BLCKSZ - DLI_PAYLOAD_START - sizeof(DliPostingHeader)) / width;
    BlockNumber next = InvalidBlockNumber;

    if (!RelationNeedsWAL(index) || key->component <= 0 || key->bucket < 0 ||
        count < 0 || pageCapacity <= 0)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                        errmsg("invalid DLI posting build configuration")));
    for (int i = 0; i < count; i++)
        if (!ValidTid(&input[i].tid) || input[i].value->dim != dimensions ||
            VARSIZE(input[i].value) != HALFVEC_SIZE(dimensions))
            ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                            errmsg("invalid halfvec or heap TID in DLI posting batch")));

    /* Write from tail to head so no existing page needs a link update. */
    for (int end = count; end > 0;)
    {
        int begin = Max(0, end - pageCapacity);
        Buffer buffer;
        GenericXLogState *wal;
        Page page;
        DliPostingHeader header;
        char *payload;

        CHECK_FOR_INTERRUPTS();
        buffer = IvfflatNewBuffer(index, MAIN_FORKNUM);
        wal = GenericXLogStart(index);
        page = GenericXLogRegisterBuffer(wal, buffer, GENERIC_XLOG_FULL_IMAGE);
        PageInit(page, BLCKSZ, 0);
        memset(&header, 0, sizeof(header));
        header.magic = DLI_POSTING_MAGIC;
        header.version = DLI_POSTING_VERSION;
        header.owner = RelationGetRelid(index);
        header.locator = index->rd_locator;
        header.self = BufferGetBlockNumber(buffer);
        header.next = next;
        header.key.component = key->component;
        header.key.bucket = key->bucket;
        memcpy(header.key.model, key->model, sizeof(key->model));
        header.dimensions = dimensions;
        header.entries = end - begin;

        payload = (char *) PageGetContents(page) + sizeof(header);
        for (int i = begin; i < end; i++)
        {
            char *item = payload + (i - begin) * width;

            memcpy(item, &input[i].tid, sizeof(ItemPointerData));
            memcpy(item + sizeof(ItemPointerData), input[i].value->x, sizeof(half) * dimensions);
        }
        header.crc = PostingChecksum(&header, payload, header.entries * width);
        memcpy(PageGetContents(page), &header, sizeof(header));
        ((PageHeader) page)->pd_lower = DLI_PAYLOAD_START + sizeof(header) + header.entries * width;
        GenericXLogFinish(wal);
        UnlockReleaseBuffer(buffer);
        next = header.self;
        end = begin;
    }
    return next;
}

static void
BadPosting(BlockNumber block)
{
    ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED),
                    errmsg("invalid DLI posting page at block %u", block)));
}

int64
DliVisitPostings(Relation index, const DliPostingKey *key, BlockNumber first,
                 int dimensions, DliPostingVisitor visit, void *context)
{
    Size width = PostingWidth(dimensions);
    BlockNumber blocks = RelationGetNumberOfBlocks(index);
    BlockNumber block = first;
    HalfVector *value = InitHalfVector(dimensions);
    char *copy = palloc(BLCKSZ);
    int64 count = 0;

    while (BlockNumberIsValid(block))
    {
        Buffer buffer;
        Page page;
        PageHeader bounds;
        DliPostingHeader header;
        const char *payload;
        Size bytes;

        CHECK_FOR_INTERRUPTS();
        if (block == 0 || block >= blocks)
            BadPosting(block);
        buffer = ReadBuffer(index, block);
        LockBuffer(buffer, BUFFER_LOCK_SHARE);
        page = BufferGetPage(buffer);
        bounds = (PageHeader) page;
        if (PageIsNew(page) || bounds->pd_lower < DLI_PAYLOAD_START + sizeof(header) ||
            bounds->pd_lower > BLCKSZ || bounds->pd_upper != BLCKSZ ||
            bounds->pd_special != BLCKSZ)
            BadPosting(block);
        memcpy(&header, PageGetContents(page), sizeof(header));
        bytes = header.entries * width;
        payload = (char *) PageGetContents(page) + sizeof(header);
        if (header.magic != DLI_POSTING_MAGIC || header.version != DLI_POSTING_VERSION ||
            header.owner != RelationGetRelid(index) ||
            !RelFileLocatorEquals(header.locator, index->rd_locator) ||
            header.self != block || header.dimensions != dimensions || header.entries == 0 ||
            (BlockNumberIsValid(header.next) && (header.next == 0 || header.next >= block)) ||
            !MatchesKey(&header.key, key) ||
            DLI_PAYLOAD_START + sizeof(header) + bytes != bounds->pd_lower ||
            !EQ_CRC32C(header.crc, PostingChecksum(&header, payload, bytes)))
            BadPosting(block);
        memcpy(copy, payload, bytes);
        UnlockReleaseBuffer(buffer);

        for (int i = 0; i < header.entries; i++)
        {
            ItemPointerData tid;
            const char *item = copy + i * width;

            memcpy(&tid, item, sizeof(tid));
            if (!ValidTid(&tid))
                BadPosting(block);
            memcpy(value->x, item + sizeof(tid), sizeof(half) * dimensions);
            visit(&tid, value, context);
        }
        count += header.entries;
        block = header.next;
    }
    pfree(copy);
    pfree(value);
    return count;
}

/* The following SQL hooks exist only in the disposable-cluster fixture. */
static void
ReadItems(ArrayType *array, Oid element, Datum **items, int *count)
{
    int16 length;
    bool byValue;
    char alignment;

    if (ARR_ELEMTYPE(array) != element || ARR_NDIM(array) > 1 ||
        array_contains_nulls(array))
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                        errmsg("bad DLI posting fixture array")));
    get_typlenbyvalalign(element, &length, &byValue, &alignment);
    deconstruct_array(array, element, length, byValue, alignment, items, NULL, count);
}

static DliPostingKey
MakeKey(int64 component, int32 bucket, bytea *digest)
{
    DliPostingKey key = {0};

    if (VARSIZE_ANY_EXHDR(digest) != PG_SHA256_DIGEST_LENGTH)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                        errmsg("bad DLI model digest length")));
    key.component = component;
    key.bucket = bucket;
    memcpy(key.model, VARDATA_ANY(digest), sizeof(key.model));
    return key;
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_test_seal_postings);
Datum
dli_test_seal_postings(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), AccessExclusiveLock);
    DliPostingKey key = MakeKey(PG_GETARG_INT64(1), PG_GETARG_INT32(2), PG_GETARG_BYTEA_PP(3));
    ArrayType *vectors = PG_GETARG_ARRAYTYPE_P(5);
    Datum *tids;
    Datum *values;
    int ntids, nvalues;
    DliPostingInput *input;
    BlockNumber first;

    if (!DliIsIndex(index))
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("expected a DLI index")));
    ReadItems(PG_GETARG_ARRAYTYPE_P(4), TIDOID, &tids, &ntids);
    ReadItems(vectors, ARR_ELEMTYPE(vectors), &values, &nvalues);
    if (ntids != nvalues || nvalues == 0)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("missing DLI fixture postings")));
    input = palloc_array(DliPostingInput, nvalues);
    for (int i = 0; i < nvalues; i++)
    {
        memcpy(&input[i].tid, DatumGetPointer(tids[i]), sizeof(ItemPointerData));
        input[i].value = (const HalfVector *) PG_DETOAST_DATUM(values[i]);
    }
    first = DliSealPostings(index, &key, input[0].value->dim, input, nvalues);
    index_close(index, NoLock);
    PG_RETURN_INT64(first);
}

extern Datum halfvec_cosine_distance(PG_FUNCTION_ARGS);

typedef struct DliFixtureScore
{
    TupleDesc desc;
    Tuplestorestate *store;
    HalfVector *query;
} DliFixtureScore;

static void
CollectScore(ItemPointer tid, HalfVector *value, void *context)
{
    DliFixtureScore *state = context;
    Datum fields[2];
    bool nulls[2] = {false, false};

    fields[0] = PointerGetDatum(tid);
    fields[1] = DirectFunctionCall2(halfvec_cosine_distance, PointerGetDatum(value),
                                    PointerGetDatum(state->query));
    tuplestore_putvalues(state->store, state->desc, fields, nulls);
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_test_score_postings);
Datum
dli_test_score_postings(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), AccessShareLock);
    DliPostingKey key = MakeKey(PG_GETARG_INT64(1), PG_GETARG_INT32(2), PG_GETARG_BYTEA_PP(3));
    int64 block = PG_GETARG_INT64(4);
    HalfVector *query = DatumGetHalfVector(PG_GETARG_DATUM(5));
    ReturnSetInfo *rsinfo;
    DliFixtureScore state;

    if (!DliIsIndex(index) || block <= 0 || block >= InvalidBlockNumber)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("bad DLI fixture index or root")));
    InitMaterializedSRF(fcinfo, MAT_SRF_USE_EXPECTED_DESC);
    rsinfo = (ReturnSetInfo *) fcinfo->resultinfo;
    state = (DliFixtureScore) {rsinfo->setDesc, rsinfo->setResult, query};
    DliVisitPostings(index, &key, (BlockNumber) block, query->dim, CollectScore, &state);
    index_close(index, AccessShareLock);
    return (Datum) 0;
}
