/* Opt-in WAL-logged temporal layout. Build starts with its insertion buffer. */
#include "postgres.h"

#include "access/generic_xlog.h"
#include "access/tableam.h"
#include "common/sha2.h"
#include "port/pg_crc32c.h"

#include "ivfflat.h"
#include "lmi_router.h"
#include "dli_directory.h"
#include "dli_postings.h"
#include "dli_am.h"

#define DLI_SERVING_MAGIC 0x444c494d
#define DLI_SERVING_VERSION 6
#define DLI_SERVING_BEGIN MAXALIGN(SizeOfPageHeaderData)

typedef struct DliServingMeta
{
    uint32 magic;
    uint32 version;
    Oid owner;
    RelFileLocator locator;
    BlockNumber root;
    int32 dimensions;
    int64 generation;
    pg_crc32c crc;
} DliServingMeta;

typedef struct DliBuildState
{
    DliBufferRoot buffer;
    int dimensions;
    double indexed;
} DliBuildState;

static pg_crc32c
MetaChecksum(const DliServingMeta *meta)
{
    pg_crc32c crc;

    INIT_CRC32C(crc);
    COMP_CRC32C(crc, meta, offsetof(DliServingMeta, crc));
    FIN_CRC32C(crc);
    return crc;
}

static DliServingMeta
ReadMeta(Relation index)
{
    Buffer buffer = ReadBuffer(index, 0);
    Page page;
    PageHeader bounds;
    DliServingMeta meta;

    LockBuffer(buffer, BUFFER_LOCK_SHARE);
    page = BufferGetPage(buffer);
    bounds = (PageHeader) page;
    if (PageIsNew(page) || bounds->pd_lower != DLI_SERVING_BEGIN + sizeof(meta) ||
        bounds->pd_upper != BLCKSZ || bounds->pd_special != BLCKSZ)
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED),
                        errmsg("invalid temporal DLI metapage"), errhint("Check the index layout and REINDEX if it has changed.")));
    memcpy(&meta, PageGetContents(page), sizeof(meta));
    UnlockReleaseBuffer(buffer);
    if (meta.magic != DLI_SERVING_MAGIC || meta.version != DLI_SERVING_VERSION ||
        meta.owner != RelationGetRelid(index) || !RelFileLocatorEquals(meta.locator, index->rd_locator) ||
        meta.root == 0 || meta.root >= RelationGetNumberOfBlocks(index) ||
        meta.dimensions < 1 || meta.dimensions > IVFFLAT_MAX_DIM || meta.generation <= 0 ||
        !EQ_CRC32C(meta.crc, MetaChecksum(&meta)))
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("invalid temporal DLI metapage identity")));
    return meta;
}

static void
Initialize(Relation index, DliBuildState *build)
{
    DliServingMeta meta = {0};
    Buffer buffer = IvfflatNewBuffer(index, MAIN_FORKNUM);
    GenericXLogState *wal;
    Page page;

    Assert(BufferGetBlockNumber(buffer) == 0);
    build->buffer.component = 1;
    build->buffer.root = DliCreateMutableBuffer(index, build->buffer.component, build->dimensions);
    meta.magic = DLI_SERVING_MAGIC;
    meta.version = DLI_SERVING_VERSION;
    meta.owner = RelationGetRelid(index);
    meta.locator = index->rd_locator;
    meta.dimensions = build->dimensions;
    meta.generation = 1;
    meta.root = DliWriteHierarchy(index, meta.generation, meta.dimensions, NULL, 0, &build->buffer);
    meta.crc = MetaChecksum(&meta);

    wal = GenericXLogStart(index);
    page = GenericXLogRegisterBuffer(wal, buffer, GENERIC_XLOG_FULL_IMAGE);
    PageInit(page, BLCKSZ, 0);
    memcpy(PageGetContents(page), &meta, sizeof(meta));
    ((PageHeader) page)->pd_lower = DLI_SERVING_BEGIN + sizeof(meta);
    GenericXLogFinish(wal);
    UnlockReleaseBuffer(buffer);
}

static bool
AppendValue(Relation index, const DliBufferRoot *buffer, int dimensions,
            ItemPointer tid, Datum datum)
{
    HalfVector *value = DatumGetHalfVector(datum);
    DliPostingInput posting = {*tid, value};
    bool indexed = false;

    /* The cosine operator class excludes zero vectors as pgvector does. */
    for (int i = 0; i < value->dim; i++)
    {
        if (HalfToFloat4(value->x[i]) != 0)
        {
            DliAppendMutableBuffer(index, buffer->root, buffer->component, dimensions, &posting);
            indexed = true;
            break;
        }
    }
    if ((Pointer) value != DatumGetPointer(datum))
        pfree(value);
    return indexed;
}

static void
BuildPosting(Relation index, ItemPointer tid, Datum *values, bool *isnull,
             bool tupleIsAlive, void *context)
{
    DliBuildState *build = context;

    /* PostgreSQL also supplies near-dead versions still needed by snapshots. */
    if (!isnull[0] && AppendValue(index, &build->buffer, build->dimensions, tid, values[0]))
        build->indexed++;
}

IndexBuildResult *
DliBuild(Relation heap, Relation index, IndexInfo *indexInfo)
{
    DliBuildState build = {0};
    IndexBuildResult *result;

    if (!DliTemporalOption(index))
        return ivfflatbuild(heap, index, indexInfo);
    if (!RelationNeedsWAL(index) || indexInfo->ii_Concurrent)
        ereport(ERROR, (errcode(ERRCODE_FEATURE_NOT_SUPPORTED),
                        errmsg("temporal DLI requires a logged, non-concurrent index build")));
    if (!LmiHalfInput(IvfflatGetTypeInfo(index)))
        ereport(ERROR, (errcode(ERRCODE_FEATURE_NOT_SUPPORTED), errmsg("temporal DLI requires halfvec cosine")));
    build.dimensions = TupleDescAttr(RelationGetDescr(index), 0)->atttypmod;
    if (build.dimensions < 1 || build.dimensions > IVFFLAT_MAX_DIM)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                        errmsg("temporal DLI requires a fixed halfvec dimension up to %d", IVFFLAT_MAX_DIM)));

    Initialize(index, &build);
    result = palloc_object(IndexBuildResult);
    result->heap_tuples = table_index_build_scan(heap, index, indexInfo, true, true, BuildPosting, &build, NULL);
    result->index_tuples = build.indexed;
    return result;
}

void
DliBuildEmpty(Relation index)
{
    if (DliTemporalOption(index))
        ereport(ERROR, (errcode(ERRCODE_FEATURE_NOT_SUPPORTED), errmsg("temporal DLI does not support unlogged indexes")));
    ivfflatbuildempty(index);
}

bool
DliInsert(Relation index, Datum *values, bool *isnull, ItemPointer tid,
          Relation heap, IndexUniqueCheck unique, bool unchanged, IndexInfo *indexInfo)
{
    DliServingMeta meta;
    DliBufferRoot buffer;
    int nlevels;
    DliLevelRoot *levels;

    if (!DliTemporalOption(index))
        return ivfflatinsert(index, values, isnull, tid, heap, unique, unchanged, indexInfo);
    if (isnull[0])
        return false;
    meta = ReadMeta(index);
    levels = DliReadHierarchy(index, meta.root, meta.generation, meta.dimensions, &nlevels, &buffer);
    pfree(levels);
    if (buffer.root == 0)
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("temporal DLI has no active insertion buffer")));
    (void) AppendValue(index, &buffer, meta.dimensions, tid, values[0]);
    return false;
}

int
DliServingDimensions(Relation index)
{
    return ReadMeta(index).dimensions;
}

int64
DliVisitServingCandidates(Relation index, HalfVector *query, DliPostingVisitor visit, void *context)
{
    DliServingMeta meta = ReadMeta(index);

    bool isNull = query == NULL;
    int64 slots;

    if (isNull)
        query = InitHalfVector(meta.dimensions);
    slots = DliVisitTemporalCandidates(index, meta.root, meta.generation, query,
                                       10, dli_temporal_budget, false, isNull, visit, context);
    if (isNull)
        pfree(query);
    return slots;
}

IndexBulkDeleteResult *
DliBulkDelete(IndexVacuumInfo *info, IndexBulkDeleteResult *stats,
              IndexBulkDeleteCallback callback, void *context)
{
    Relation index = info->index;
    DliServingMeta meta;
    DliLevelRoot *levels;
    DliBufferRoot buffer;
    DliPostingPruneStats pruned;
    int nlevels;

    if (!DliTemporalOption(index))
        return ivfflatbulkdelete(info, stats, callback, context);
    if (stats == NULL)
        stats = palloc0_object(IndexBulkDeleteResult);
    stats->num_index_tuples = 0;
    meta = ReadMeta(index);
    levels = DliReadHierarchy(index, meta.root, meta.generation, meta.dimensions, &nlevels, &buffer);
    if (buffer.root != 0)
    {
        pruned = DliPruneMutableBuffer(index, buffer.root, buffer.component, meta.dimensions,
                                       callback, context);
        stats->tuples_removed += pruned.removed;
        stats->num_index_tuples += pruned.live;
    }
    for (int i = 0; i < nlevels; i++)
    {
        DliLevelRoot *level = &levels[i];
        DliBucketRoot *buckets = DliReadLevelDirectory(index, meta.dimensions, level);
        DliPostingKey key = {0};

        key.component = level->component;
        memcpy(key.model, level->modelDigest, sizeof(key.model));
        for (int b = 0; b < level->buckets; b++)
        {
            key.bucket = b;
            pruned = DliPrunePostings(index, &key, buckets[b].root, meta.dimensions,
                                      callback, context);
            stats->tuples_removed += pruned.removed;
            stats->num_index_tuples += pruned.live;
        }
        pfree(buckets);
    }
    pfree(levels);
    stats->estimated_count = true;
    return stats;
}

IndexBulkDeleteResult *
DliVacuumCleanup(IndexVacuumInfo *info, IndexBulkDeleteResult *stats)
{
    if (!DliTemporalOption(info->index))
        return ivfflatvacuumcleanup(info, stats);
    if (stats != NULL)
        stats->num_pages = RelationGetNumberOfBlocks(info->index);
    return stats;
}
