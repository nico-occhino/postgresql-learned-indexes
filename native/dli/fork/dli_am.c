/* Opt-in WAL-logged temporal layout. Build starts with its insertion buffer. */
#include "postgres.h"

#include <math.h>

#include "access/generic_xlog.h"
#include "access/genam.h"
#include "access/stratnum.h"
#include "access/table.h"
#include "access/xact.h"
#include "access/xlog.h"
#include "catalog/index.h"
#include "catalog/namespace.h"
#include "catalog/pg_class_d.h"
#include "catalog/pg_type_d.h"
#include "miscadmin.h"
#include "optimizer/cost.h"
#include "optimizer/optimizer.h"
#include "executor/tuptable.h"
#include "utils/acl.h"
#include "utils/fmgroids.h"
#include "utils/relcache.h"
#include "utils/spccache.h"
#include "utils/lsyscache.h"
#include "utils/memutils.h"
#include "utils/snapmgr.h"
#include "access/tableam.h"
#include "common/sha2.h"
#include "common/cryptohash.h"
#include "funcapi.h"
#include "portability/instr_time.h"
#include "storage/buffile.h"
#include "utils/array.h"
#include "port/pg_crc32c.h"
#include "port/pg_bswap.h"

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

static Oid
SelectorRelation(void)
{
    return get_relname_relid("temporal_generations", get_namespace_oid("dli_research", false));
}

/* Readers already hold the index relation lock. Maintenance holds the
 * exclusive lock until transaction end. SnapshotSelf finds the current
 * selector even when the caller's heap snapshot predates publication. */
static DliServingMeta
ReadCurrent(Relation index)
{
    DliServingMeta meta = ReadMeta(index);
    Oid catalogOid = SelectorRelation();

    if (OidIsValid(catalogOid))
    {
        Relation catalog = table_open(catalogOid, AccessShareLock);
        TableScanDesc scan = table_beginscan(catalog, SnapshotSelf, 0, NULL);
        TupleTableSlot *slot = table_slot_create(catalog, NULL);

        while (table_scan_getnextslot(scan, ForwardScanDirection, slot))
        {
            bool isnull;
            Oid owner = DatumGetObjectId(slot_getattr(slot, 1, &isnull));
            Oid file = DatumGetObjectId(slot_getattr(slot, 2, &isnull));

            if (owner == RelationGetRelid(index) && file == index->rd_locator.relNumber)
            {
                int64 root;

                meta.generation = DatumGetInt64(slot_getattr(slot, 3, &isnull));
                root = DatumGetInt64(slot_getattr(slot, 4, &isnull));
                if (meta.generation <= 1 || root <= 0 || root >= InvalidBlockNumber)
                    ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("invalid temporal DLI selector")));
                meta.root = (BlockNumber) root;
                break;
            }
            ExecClearTuple(slot);
        }
        ExecDropSingleTupleTableSlot(slot);
        table_endscan(scan);
        table_close(catalog, AccessShareLock);
    }
    return meta;
}

/* Planning must not walk the selector heap. Resolve the maintained primary
 * key and look up exactly the relation/file pair under the serving snapshot. */
static bool
ReadPlannerMeta(Relation index, DliServingMeta *meta)
{
    Oid catalogOid = SelectorRelation();
    Relation catalog;
    Relation primary;
    Oid primaryOid;
    ScanKeyData keys[2];
    IndexScanDesc scan;
    TupleTableSlot *slot;

    *meta = ReadMeta(index);
    if (!OidIsValid(catalogOid))
        return true;
    catalog = table_open(catalogOid, AccessShareLock);
    primaryOid = RelationGetPrimaryKeyIndex(catalog, false);
    primary = OidIsValid(primaryOid) ? try_index_open(primaryOid, AccessShareLock) : NULL;
    if (primary == NULL || !primary->rd_index->indisvalid)
    {
        if (primary != NULL)
            index_close(primary, AccessShareLock);
        table_close(catalog, AccessShareLock);
        return false;
    }

    ScanKeyInit(&keys[0], 1, BTEqualStrategyNumber, F_OIDEQ,
                ObjectIdGetDatum(RelationGetRelid(index)));
    ScanKeyInit(&keys[1], 2, BTEqualStrategyNumber, F_OIDEQ,
                ObjectIdGetDatum(index->rd_locator.relNumber));
    slot = table_slot_create(catalog, NULL);
    scan = index_beginscan(catalog, primary, SnapshotSelf, NULL, 2, 0);
    index_rescan(scan, keys, 2, NULL, 0);
    if (index_getnext_slot(scan, ForwardScanDirection, slot))
    {
        bool isnull;
        int64 block;

        meta->generation = DatumGetInt64(slot_getattr(slot, 3, &isnull));
        block = DatumGetInt64(slot_getattr(slot, 4, &isnull));
        if (isnull || meta->generation <= 1 || block <= 0 || block >= InvalidBlockNumber)
            elog(ERROR, "invalid temporal DLI planner selector");
        meta->root = (BlockNumber) block;
    }
    index_endscan(scan);
    ExecDropSingleTupleTableSlot(slot);
    index_close(primary, AccessShareLock);
    table_close(catalog, AccessShareLock);
    return true;
}

bool
DliEstimateTemporalCost(Relation index, PlannerInfo *root, IndexPath *path,
                        Cost *startup, Cost *total, double *pages)
{
    DliServingMeta meta;
    DliLevelRoot *levels;
    DliBufferRoot buffer;
    int nlevels;
    int64 bufferSlots;
    double slots, target, avgBucket = 0, buckets = 0;
    double metadataPages = 2;
    double weights = 0;
    double randomCost;
    Cost inputCost;
    Path sortPath = {0};
    QualCost distanceCost;

    /* Residual predicates can exhaust the fixed candidate set before LIMIT.
     * Preserve the existing estimate until the AM models that behavior. */
    if (path->indexinfo->indrestrictinfo != NIL || path->path.param_info != NULL)
        return false;
    if (!ReadPlannerMeta(index, &meta))
        return false;
    levels = DliReadHierarchy(index, meta.root, meta.generation, meta.dimensions,
                              &nlevels, &buffer);
    bufferSlots = DliMutablePostingSlots(index, &buffer, meta.dimensions);
    metadataPages += buffer.root != 0;
    slots = bufferSlots;
    for (int i = 0; i < nlevels; i++)
    {
        int bytes;

        metadataPages += DliEstimateRouterIO(index, meta.dimensions, &levels[i], &bytes);
        weights += (bytes - 16) / sizeof(float);
        slots += levels[i].rows;
        buckets += levels[i].buckets;
        avgBucket = Max(avgBucket, (double) levels[i].rows / levels[i].buckets);
    }
    pfree(levels);

    /* Budget counts physical slots. A whole buffer or bucket can overshoot
     * the target. Use the largest level mean as an estimate for the final
     * bucket, since the plan has no query-specific bucket distribution. */
    target = Min(slots, (double) dli_temporal_budget + Max(bufferSlots, avgBucket));
    if (target > PG_INT64_MAX / 2)
        return false;
    *pages = metadataPages + DliPostingPagesNeeded(meta.dimensions, (int64) ceil(target));
    if (slots > bufferSlots)
    {
        /* Charge for one partial tail page per estimated selected bucket. */
        const double average = (slots - bufferSlots) / buckets;

        *pages += Min(buckets, ceil(target / average));
    }

    get_tablespace_page_costs(path->indexinfo->reltablespace, &randomCost, NULL);
    cost_qual_eval(&distanceCost, path->indexorderbys, root);
    inputCost = *pages * randomCost + distanceCost.startup +
        target * (cpu_index_tuple_cost + distanceCost.per_tuple) +
        (weights + buckets) * cpu_operator_cost;

    /* Temporal DLI visits and sorts the whole candidate set before it emits
     * a TID. Use the core unbounded sort estimate, including work_mem spill,
     * even for LIMIT. The core planner adds heap fetch and residual-qual cost. */
    cost_sort(&sortPath, root, NIL, 0, inputCost, target,
              sizeof(float8) + sizeof(ItemPointerData), 0, work_mem, -1);
    *startup = sortPath.startup_cost;
    *total = sortPath.total_cost;
    return true;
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

    /* The cosine operator class excludes zero vectors as pgvector does.
     * They are valid L2 and inner-product rows. */
    if (DliIndexMetric(index) != DLI_METRIC_COSINE)
    {
        DliAppendMutableBuffer(index, buffer->root, buffer->component, dimensions, &posting);
        indexed = true;
    }
    else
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
        ereport(ERROR, (errcode(ERRCODE_FEATURE_NOT_SUPPORTED), errmsg("temporal DLI requires halfvec")));
    (void) DliIndexMetric(index);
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
    meta = ReadCurrent(index);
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
    DliServingMeta meta = ReadCurrent(index);

    bool isNull = query == NULL;
    int64 slots;
    StringInfo selection = dli_temporal_trace_buckets ? makeStringInfo() : NULL;

    if (isNull)
        query = InitHalfVector(meta.dimensions);
    slots = DliVisitTemporalCandidates(index, meta.root, meta.generation, query,
                                       10, dli_temporal_budget, false, isNull, visit, context, selection);
    if (selection != NULL)
    {
        elog(NOTICE, "Temporal DLI buckets: generation=" INT64_FORMAT " [%s]",
             meta.generation, selection->data);
        pfree(selection->data);
        pfree(selection);
    }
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
    meta = ReadCurrent(index);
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
        int64 live;
        DliBucketRoot *buckets = DliReadTrackedLevelDirectory(index, meta.dimensions, level, &live);
        DliPostingKey key = {0};

        key.component = level->component;
        memcpy(key.model, level->modelDigest, sizeof(key.model));
        for (int b = 0; b < level->buckets; b++)
        {
            key.bucket = b;
            pruned = DliPrunePostings(index, &key, buckets[b].root, meta.dimensions,
                                      live >= 0 ? level : NULL, callback, context);
            stats->tuples_removed += pruned.removed;
            stats->num_index_tuples += pruned.live;
        }
        pfree(buckets);
    }
    pfree(levels);
    stats->estimated_count = true;
    if (((IvfflatOptions *) index->rd_options)->recycle_postings)
        DliRecycleFault("vacuum");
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

/* 5,000 in every released study. The scale study builds with 10,000. */
#ifndef DLI_BUFFER_CAPACITY
#define DLI_BUFFER_CAPACITY 5000
#endif
#define DLI_ARITY 10

typedef struct DliBucketBuild
{
    DliPostingInput *entries;
    int count;
    int capacity;
} DliBucketBuild;

typedef struct DliMerge
{
    DliBucketBuild *buckets;
    LmiModel *router;
    DliMetric metric;
    int retainedBucket;
    int64 assigned;
    DliRecycle *pool;
} DliMerge;

static void
CountLive(ItemPointer tid, HalfVector *value, void *context)
{
    (*(int64 *) context)++;
}

static void
StoreMerged(ItemPointer tid, HalfVector *value, void *context)
{
    DliMerge *merge = context;
    int bucket = merge->retainedBucket;
    DliBucketBuild *build;
    Size bytes = HALFVEC_SIZE(value->dim);
    HalfVector *copy;

    if (bucket < 0)
    {
        HalfVector *routed = DliRouteInput(merge->metric, value);

        bucket = LmiAssign(merge->router, PointerGetDatum(routed));
        if (routed != value)
            pfree(routed);
        merge->assigned++;
    }
    build = &merge->buckets[bucket];
    if (build->count == build->capacity)
    {
        int capacity = build->capacity ? build->capacity * 2 : 64;

        if (build->entries)
            build->entries = repalloc_array(build->entries, DliPostingInput, capacity);
        else
            build->entries = palloc_array(DliPostingInput, capacity);
        build->capacity = capacity;
    }
    copy = palloc(bytes);
    memcpy(copy, value, bytes);
    build->entries[build->count++] = (DliPostingInput) {*tid, copy};
}

static void
RememberReplacedPage(BlockNumber block, void *context)
{
    DliMerge *merge = context;

    DliRememberRetiredPosting(block, merge->pool);
}

/* The visitor handles only postings that VACUUM has not certified dead.
 * Heap visibility belongs to the executor. In particular, compaction never
 * discards postings merely because the maintainer cannot see their versions. */
static void
VisitLevel(Relation index, const DliLevelRoot *level, int dimensions,
           DliPostingVisitor visit, void *context, bool retain, DliBlockVisitor collect)
{
    DliBucketRoot *buckets = DliReadLevelDirectory(index, dimensions, level);
    DliPostingKey key = {0};

    key.component = level->component;
    memcpy(key.model, level->modelDigest, sizeof(key.model));
    for (int b = 0; b < level->buckets; b++)
    {
        key.bucket = b;
        if (retain)
            ((DliMerge *) context)->retainedBucket = b;
        if (DliVisitPostingsCollectPages(index, &key, buckets[b].root, dimensions, visit, collect, context) != buckets[b].rows)
            elog(ERROR, "temporal DLI compaction found a posting count mismatch");
    }
    pfree(buckets);
}

static void
PublishGeneration(Relation index, int64 generation, BlockNumber root)
{
    Oid types[4] = {OIDOID, OIDOID, INT8OID, INT8OID};
    Datum values[4] = {ObjectIdGetDatum(RelationGetRelid(index)),
                       ObjectIdGetDatum(index->rd_locator.relNumber),
                       Int64GetDatum(generation), Int64GetDatum(root)};

    if (SPI_connect() != SPI_OK_CONNECT ||
        SPI_execute_with_args(
            "INSERT INTO dli_research.temporal_generations VALUES ($1,$2,$3,$4) "
            "ON CONFLICT (index_oid, physical_file) DO UPDATE "
            "SET generation=EXCLUDED.generation, root=EXCLUDED.root",
            4, types, values, NULL, false, 0) != SPI_OK_INSERT ||
        SPI_processed != 1 || SPI_finish() != SPI_OK_FINISH)
        elog(ERROR, "could not publish temporal DLI generation");
}

typedef struct DliTrainingExport
{
    char *next;
    int64 copied;
    int64 visited;
    int64 first;
    int64 count;
} DliTrainingExport;

static void
ExportTrainingVector(ItemPointer tid, HalfVector *value, void *context)
{
    DliTrainingExport *data = context;
    int64 position = data->visited++;

    if (position < data->first || position - data->first >= data->count)
        return;

    for (int i = 0; i < value->dim; i++)
    {
        uint16 bits;
        memcpy(&bits, &value->x[i], sizeof(bits));
        bits = pg_hton16(bits);
        memcpy(data->next, &bits, sizeof(bits));
        data->next += sizeof(bits);
    }
    data->copied++;
}

/* The exporter retains only the selected raw words in a PostgreSQL-managed
 * temporary file. The executor consumes bounded frames from a target-list
 * SRF. Incomplete consumption leaves cleanup to the file resource owner. */
typedef struct DliTrainingStream
{
    MemoryContext context;
    BufFile *file;
    pg_cryptohash_ctx *hash;
    int64 *ordinals;
    int64 sampled;
    int64 selected;
    int64 visited;
    int64 remaining;
    Size width;
    uint32 header[3];
    uint64 footer[3];
    uint8 digest[PG_SHA256_DIGEST_LENGTH];
} DliTrainingStream;

static void
SpoolTrainingVector(ItemPointer tid, HalfVector *value, void *context)
{
    DliTrainingStream *stream = context;
    int64 ordinal = stream->visited++;
    uint16 words[IVFFLAT_MAX_DIM];

    /* Include unsampled values in the hash using the legacy network order. */
    for (int i = 0; i < value->dim; i++)
    {
        uint16 bits;

        memcpy(&bits, &value->x[i], sizeof(bits));
        words[i] = pg_hton16(bits);
    }
    if (pg_cryptohash_update(stream->hash, (const uint8 *) words, stream->width) < 0)
        elog(ERROR, "could not hash temporal DLI training input");
    if (stream->sampled == 0 ||
        (stream->selected < stream->sampled && stream->ordinals[stream->selected] == ordinal))
    {
        BufFileWrite(stream->file, words, stream->width);
        stream->selected++;
    }
}

static void
PrepareTrainingStream(FunctionCallInfo fcinfo, DliTrainingStream *stream, Relation index,
                      const DliServingMeta *meta, const DliBufferRoot *buffer,
                      const DliLevelRoot *levels, int nlevels, int position, int buckets,
                      int64 rows)
{
    MemoryContext old;
    instr_time started;
    instr_time elapsed;

    if (rows <= 0 || rows > PG_UINT32_MAX)
        elog(ERROR, "invalid temporal DLI training population");
    if (!PG_ARGISNULL(2))
    {
        Datum *values;
        bool *nulls;
        int count;
        int16 typeLength;
        bool typeByVal;
        char typeAlign;
        ArrayType *array = PG_GETARG_ARRAYTYPE_P(2);

        if (ARR_NDIM(array) != 1)
            elog(ERROR, "temporal DLI sample ordinals must be a nonempty array");
        get_typlenbyvalalign(INT8OID, &typeLength, &typeByVal, &typeAlign);
        deconstruct_array(array, INT8OID, typeLength, typeByVal, typeAlign, &values, &nulls, &count);
        if (count <= 0 || count > rows)
            elog(ERROR, "invalid temporal DLI sample size");
        stream->sampled = count;
        stream->ordinals = palloc_array(int64, count);
        for (int i = 0; i < count; i++)
        {
            int64 ordinal = DatumGetInt64(values[i]);

            if (nulls[i] || ordinal < 0 || ordinal >= rows ||
                (i > 0 && ordinal <= stream->ordinals[i - 1]))
                elog(ERROR, "temporal DLI sample ordinals must be unique, sorted, and in range");
            stream->ordinals[i] = ordinal;
        }
    }
    stream->width = meta->dimensions * sizeof(half);
    stream->header[0] = pg_hton32(meta->dimensions);
    stream->header[1] = pg_hton32(buckets);
    stream->header[2] = pg_hton32((uint32) rows);
    stream->hash = pg_cryptohash_create(PG_SHA256);
    if (pg_cryptohash_init(stream->hash) < 0 ||
        pg_cryptohash_update(stream->hash, (const uint8 *) stream->header, sizeof(stream->header)) < 0)
        elog(ERROR, "could not start temporal DLI training hash");

    old = MemoryContextSwitchTo(stream->context);
    stream->file = BufFileCreateTemp(false);
    MemoryContextSwitchTo(old);
    INSTR_TIME_SET_CURRENT(started);
    DliVisitMutableBuffer(index, buffer->root, buffer->component, meta->dimensions, SpoolTrainingVector, stream);
    for (int i = 0; i < nlevels && levels[i].position <= position; i++)
        VisitLevel(index, &levels[i], meta->dimensions, SpoolTrainingVector, stream, false, NULL);
    stream->remaining = stream->sampled > 0 ? stream->sampled : rows;
    if (stream->visited != rows || stream->selected != stream->remaining)
        elog(ERROR, "temporal DLI source changed during training export");
    if (pg_cryptohash_final(stream->hash, stream->digest, sizeof(stream->digest)) < 0)
        elog(ERROR, "could not finish temporal DLI training hash");
    pg_cryptohash_free(stream->hash);
    if (BufFileSeek(stream->file, 0, 0, SEEK_SET) != 0)
        elog(ERROR, "could not rewind temporal DLI training spool");
    INSTR_TIME_SET_CURRENT(elapsed);
    INSTR_TIME_SUBTRACT(elapsed, started);
    stream->footer[0] = pg_hton64((uint64) meta->generation);
    stream->footer[1] = pg_hton64((uint64) stream->visited);
    stream->footer[2] = pg_hton64(INSTR_TIME_GET_MICROSEC(elapsed));
}

static double
EndPhase(instr_time *started)
{
    instr_time now;
    instr_time elapsed;

    INSTR_TIME_SET_CURRENT(now);
    elapsed = now;
    INSTR_TIME_SUBTRACT(elapsed, *started);
    *started = now;
    return INSTR_TIME_GET_MILLISEC(elapsed);
}

static void
RememberOldDirectory(BlockNumber block, void *context)
{
    DliRememberRetiredMetadata(block, context, DLI_LEVEL_DIRECTORY);
}

static void
RememberOldModel(BlockNumber block, void *context)
{
    DliRememberRetiredMetadata(block, context, DLI_LEVEL_MODEL);
}

/* Compare active roots while publication holds both relation locks. The
 * checked generation-one fallback has no learned directory or model. */
static void
RememberObsoleteMetadata(Relation index, const DliServingMeta *before,
                         const DliLevelRoot *old, int oldCount,
                         const DliLevelRoot *next, int nextCount, DliRecycle *pool)
{
    if (before->generation == 1)
        return;
    pool->sourceComponent = before->generation;
    DliRememberRetiredMetadata(before->root, pool, DLI_HIERARCHY);
    for (int i = 0; i < oldCount; i++)
    {
        bool keepDirectory = false;
        bool keepModel = false;

        for (int j = 0; j < nextCount; j++)
        {
            keepDirectory |= old[i].directory == next[j].directory;
            keepModel |= old[i].modelRoot == next[j].modelRoot;
        }
        for (int j = 0; j < i; j++)
            keepModel |= old[i].modelRoot == old[j].modelRoot;
        if (!keepDirectory)
        {
            pool->sourceComponent = old[i].component;
            pfree(DliReadLevelDirectoryWithPages(index, before->dimensions, &old[i],
                                                 RememberOldDirectory, pool));
        }
        if (!keepModel)
        {
            pool->sourceComponent = old[i].modelComponent;
            pfree(DliReadLevelModelWithPages(index, before->dimensions, &old[i],
                                             RememberOldModel, pool));
        }
    }
}

/* Live slots of one level. A tracked directory stores the count, which
 * pruning updates in the same WAL record as the posting page. Without
 * tracking, read every posting. */
static int64
LevelLive(Relation index, const DliLevelRoot *level, int dimensions)
{
    int64 live = -1;

    if (((IvfflatOptions *) index->rd_options)->track_live)
        pfree(DliReadTrackedLevelDirectory(index, dimensions, level, &live));
    if (live < 0)
    {
        live = 0;
        VisitLevel(index, level, dimensions, CountLive, &live, false, NULL);
    }
    return live;
}

/* Decide from VACUUM-approved live slots while publication holds the heap
 * and index locks. The default output already includes every shallower
 * level through the original destination. */
static int
ConsolidationTarget(Relation index, const DliServingMeta *meta,
                    const DliLevelRoot *levels, int nlevels, int position,
                    int64 ordinaryRows, int64 *sources, int64 *retained)
{
    int deepest = nlevels - 1;
    int64 live = 0;
    int64 merged = ordinaryRows;

    while (deepest >= 0 && levels[deepest].position > position)
    {
        live = LevelLive(index, &levels[deepest], meta->dimensions);
        if (live > 0)
            break;
        deepest--;
    }
    /* ordinaryRows * 4 > live, expressed without multiplication overflow. */
    if (live == 0 || ordinaryRows <= live / 4)
        return -1;
    for (int i = 0; i < deepest; i++)
    {
        if (levels[i].position > position)
            merged += LevelLive(index, &levels[i], meta->dimensions);
    }
    if (merged > (int64) DLI_BUFFER_CAPACITY * levels[deepest].buckets - live)
        return -1;
    *sources = merged;
    *retained = live;
    return deepest;
}

static Datum
MaintainTemporal(FunctionCallInfo fcinfo, bool export, DliTrainingStream *stream, bool vacuum)
{
    Oid indexOid;
    Oid heapOid;
    Relation heap;
    Relation index;
    DliServingMeta meta;
    DliLevelRoot *levels;
    DliLevelRoot destination = {0};
    DliLevelRoot output[DLI_MAX_LEVELS];
    DliBufferRoot buffer;
    DliBucketRoot *roots;
    DliMerge merge = {0};
    DliRecycle pool = {0};
    bool recycle;
    double reserveMs = 0, retirementMs = 0;
    uint64 reserveWal = 0, retirementWal = 0;
    DliPostingKey key = {0};
    int64 incoming = 0;
    int64 capacity = DLI_BUFFER_CAPACITY;
    int64 retained = 0;
    int64 generation;
    int64 before;
    int nlevels;
    int existing = 0;
    int position = 0;
    int buckets = 1;
    int outCount = 0;
    bool reuse;
    const int retrainArg = export ? 1 : 2;
    instr_time stage;
    double lockMs, hierarchyMs, countMs, modelMs, assignMs, sealMs, metadataMs, selectorMs;
    bool retrain = !vacuum && !PG_ARGISNULL(retrainArg) && PG_GETARG_BOOL(retrainArg);
    BlockNumber root;
    char modelHash[2 * PG_SHA256_DIGEST_LENGTH + 1];

    if (PG_ARGISNULL(0))
        elog(ERROR, "a temporal DLI index is required");
    indexOid = PG_GETARG_OID(0);
    if (!object_ownercheck(RelationRelationId, indexOid, GetOuterUserId()))
        aclcheck_error(ACLCHECK_NOT_OWNER, OBJECT_INDEX, get_rel_name(indexOid));

    /* Follow ordinary heap-before-index lock ordering. Retain both locks
     * until commit so no writer can target the retired buffer. */
    INSTR_TIME_SET_CURRENT(stage);
    heapOid = IndexGetRelation(indexOid, false);
    heap = table_open(heapOid, ShareLock);
    index = index_open(indexOid, AccessExclusiveLock);
    lockMs = EndPhase(&stage);
    if (!DliTemporalOption(index) || IndexGetRelation(indexOid, false) != heapOid ||
        !object_ownercheck(RelationRelationId, indexOid, GetOuterUserId()))
        elog(ERROR, "expected an owned temporal DLI index");

    recycle = ((IvfflatOptions *) index->rd_options)->recycle_postings;
    if (recycle && IsolationUsesXactSnapshot())
        elog(ERROR, "temporal DLI posting recycling requires READ COMMITTED maintenance");

    meta = ReadCurrent(index);
    levels = DliReadHierarchy(index, meta.root, meta.generation, meta.dimensions, &nlevels, &buffer);
    hierarchyMs = EndPhase(&stage);
    if (vacuum)
    {
        /* Index VACUUM has already marked safely removable TIDs. Rewrite
         * one learned component while retaining the live insertion buffer. */
        for (existing = nlevels - 1; existing >= 0; existing--)
        {
            const DliLevelRoot *level = &levels[existing];

            retained = 0;
            VisitLevel(index, level, meta.dimensions, CountLive, &retained, false, NULL);
            /* dead/physical > 1/5, using an exact division boundary. */
            if (retained > 0 && level->rows - retained > level->rows / 5)
            {
                position = level->position;
                buckets = level->buckets;
                break;
            }
        }
        if (existing < 0)
        {
            index_close(index, AccessExclusiveLock);
            table_close(heap, ShareLock);
            PG_RETURN_DATUM(DirectFunctionCall1(jsonb_in,
                CStringGetDatum("{\"published\":false,\"reason\":\"vacuum_threshold\"}")));
        }
    }
    else
    {
        DliVisitMutableBuffer(index, buffer.root, buffer.component, meta.dimensions, CountLive, &incoming);
        if (incoming < DLI_BUFFER_CAPACITY)
        {
            index_close(index, AccessExclusiveLock);
            table_close(heap, ShareLock);
            if (export)
                PG_RETURN_BYTEA_P((bytea *) cstring_to_text(""));
            PG_RETURN_DATUM(DirectFunctionCall1(jsonb_in,
                CStringGetDatum(psprintf("{\"published\":false,\"buffer\":%lld}", (long long) incoming))));
        }

        /* Descend until the buffer and each shallower level fit in the target.
         * Stored counts include retired slots, so count valid TIDs for planning. */
        for (;; position++)
        {
            retained = 0;
            if (buckets > IVFFLAT_MAX_LISTS / DLI_ARITY)
                elog(ERROR, "temporal DLI compaction exceeds the native router bucket limit");
            buckets *= DLI_ARITY;
            capacity *= DLI_ARITY;
            if (existing < nlevels && levels[existing].position == position)
                VisitLevel(index, &levels[existing], meta.dimensions, CountLive, &retained, false, NULL);
            if (incoming <= capacity - retained)
                break;
            incoming += retained;
            if (existing < nlevels && levels[existing].position == position)
                existing++;
        }
        if (dli_temporal_consolidate)
        {
            int target = ConsolidationTarget(index, &meta, levels, nlevels, position,
                                             incoming + retained, &incoming, &retained);

            if (target >= 0)
            {
                existing = target;
                position = levels[target].position;
                buckets = levels[target].buckets;
            }
        }
    }
    countMs = EndPhase(&stage);
    reuse = retained > 0 && !retrain;
    if (export)
    {
        int64 rows = incoming + retained;
        Size width = meta.dimensions * sizeof(half);
        int64 first = 0;
        int64 requested = rows;
        uint32 header[3];
        bytea *bytes;
        DliTrainingExport training;
        Size size;

        if (reuse)
        {
            index_close(index, NoLock);
            table_close(heap, NoLock);
            PG_RETURN_BYTEA_P((bytea *) cstring_to_text(""));
        }
        if (stream != NULL)
        {
            PrepareTrainingStream(fcinfo, stream, index, &meta, &buffer, levels, nlevels,
                                  position, buckets, rows);
            index_close(index, NoLock);
            table_close(heap, NoLock);
            PG_RETURN_NULL();
        }
        if (PG_NARGS() == 4)
        {
            if (PG_ARGISNULL(2) || PG_ARGISNULL(3))
                elog(ERROR, "temporal DLI training needs an explicit range");
            first = PG_GETARG_INT64(2);
            requested = PG_GETARG_INT64(3);
            if (first < 0 || requested < 0 || first > rows || requested > rows - first ||
                (requested == 0 && first != 0))
                elog(ERROR, "invalid temporal DLI training range");
        }
        if (rows <= 0 || rows > PG_UINT32_MAX ||
            requested > (MaxAllocSize - VARHDRSZ - sizeof(header)) / width)
            elog(ERROR, "temporal DLI training export is too large for one PostgreSQL bytea");
        size = VARHDRSZ + sizeof(header) + requested * width;
        bytes = palloc(size);
        SET_VARSIZE(bytes, size);
        header[0] = pg_hton32(meta.dimensions);
        header[1] = pg_hton32(buckets);
        /* A zero-length range is a metadata-only handshake. Other ranges
         * describe their own length and carry rows in native traversal order. */
        header[2] = pg_hton32((uint32) (requested == 0 ? rows : requested));
        memcpy(VARDATA(bytes), header, sizeof(header));
        if (requested > 0)
        {
            training = (DliTrainingExport) {VARDATA(bytes) + sizeof(header), 0, 0, first, requested};
            DliVisitMutableBuffer(index, buffer.root, buffer.component, meta.dimensions, ExportTrainingVector, &training);
            for (int i = 0; i < nlevels && levels[i].position <= position; i++)
                VisitLevel(index, &levels[i], meta.dimensions, ExportTrainingVector, &training, false, NULL);
            if (training.copied != requested || training.visited != rows)
                elog(ERROR, "temporal DLI training export changed while locked");
        }
        /* Keep this snapshot quiescent until the caller installs the model
         * through compact_temporal in the same transaction. */
        index_close(index, NoLock);
        table_close(heap, NoLock);
        PG_RETURN_BYTEA_P(bytes);
    }
    if (!vacuum && reuse && !PG_ARGISNULL(1))
        elog(ERROR, "occupied temporal DLI destination reuses its installed router");
    if (!reuse && PG_ARGISNULL(1))
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                        errmsg("temporal DLI compaction requires a trained model for level %d with %d buckets",
                               position + 1, buckets)));

    INSTR_TIME_SET_CURRENT(stage);
    before = RelationGetNumberOfBlocks(index);
    if (meta.generation >= (DLI_RECYCLE_COMPONENT_MIN - 2) / 2)
        elog(ERROR, "temporal DLI generation identity overflow");
    generation = meta.generation + 1;
    if (recycle)
    {
        DliServingMeta fallback = ReadMeta(index);
        DliBufferRoot fallbackBuffer;
        int fallbackLevels;

        /* V6 builds have only the initial mutable buffer at the fallback.
         * Refuse to infer eligibility if that invariant ever changes. */
        pfree(DliReadHierarchy(index, fallback.root, fallback.generation,
                              fallback.dimensions, &fallbackLevels, &fallbackBuffer));
        if (fallbackLevels != 0 || fallbackBuffer.component != 1)
            elog(ERROR, "temporal DLI posting recycling found a learned fallback");
        destination.component = DliNewRecycleComponent();
        pool.active = levels;
        pool.nactive = nlevels;
        pool.activeBuffer = buffer.component;
        merge.pool = &pool;
    }
    else
        destination.component = 2 * generation;
    destination.buckets = buckets;
    destination.position = position;
    destination.rows = incoming + retained;
    if (reuse)
    {
        const DliLevelRoot *source = &levels[existing];

        destination.modelRoot = source->modelRoot;
        destination.modelComponent = source->modelComponent;
        memcpy(destination.modelDigest, source->modelDigest, sizeof(destination.modelDigest));
    }
    else
    {
        bytea *model = PG_GETARG_BYTEA_PP(1);

        destination.modelRoot = DliWriteLevelModel(index, meta.dimensions, &destination,
                              (unsigned char *) VARDATA_ANY(model), VARSIZE_ANY_EXHDR(model));
    }
    merge.metric = DliIndexMetric(index);
    merge.router = DliReadLevelModel(index, meta.dimensions, &destination);
    modelMs = EndPhase(&stage);
    merge.buckets = palloc0_array(DliBucketBuild, buckets);
    merge.retainedBucket = -1;
    if (!vacuum)
        DliVisitMutableBuffer(index, buffer.root, buffer.component, meta.dimensions, StoreMerged, &merge);
    for (int i = vacuum ? existing : 0; i < nlevels && levels[i].position <= position; i++)
    {
        pool.sourceComponent = levels[i].component;
        VisitLevel(index, &levels[i], meta.dimensions, StoreMerged, &merge,
                   reuse && levels[i].position == position, recycle ? RememberReplacedPage : NULL);
    }

    if (!vacuum && recycle && ((IvfflatOptions *) index->rd_options)->recycle_drained_buffer)
        DliRememberDrainedBuffer(index, &buffer, meta.dimensions, meta.generation, &pool);

    assignMs = EndPhase(&stage);
    if (recycle)
    {
        int64 needed = 0;
        XLogRecPtr wal;

        for (int b = 0; b < buckets; b++)
            needed += DliPostingPagesNeeded(meta.dimensions, merge.buckets[b].count);
        DliRecycleFault("before_reservation");
        wal = GetXLogInsertRecPtr();
        DliReservePostingPages(index, meta.generation, needed, &pool);
        if (!vacuum && meta.generation > 1 &&
            ((IvfflatOptions *) index->rd_options)->recycle_buffer_anchors)
        {
            /* The drained chain and anchor were validated under the same
             * publication locks. Record a separate single-block grant. */
            pool.sourceComponent = buffer.component;
            DliRememberRetiredAnchor(buffer.root, &pool);
        }
        reserveWal = GetXLogInsertRecPtr() - wal;
        DliRecycleFault("after_reservation");
        reserveMs = EndPhase(&stage);
    }
    roots = palloc0_array(DliBucketRoot, buckets);
    key.component = destination.component;
    memcpy(key.model, destination.modelDigest, sizeof(key.model));
    for (int b = 0; b < buckets; b++)
    {
        key.bucket = b;
        roots[b].rows = merge.buckets[b].count;
        roots[b].root = DliSealPostingsRecycled(index, &key, meta.dimensions,
                                                merge.buckets[b].entries, merge.buckets[b].count,
                                                recycle ? &pool : NULL);
    }
    sealMs = EndPhase(&stage);
    destination.directory = DliWriteLevelDirectory(index, meta.dimensions, &destination, roots);
    if (vacuum)
        for (int i = 0; i < existing; i++)
            output[outCount++] = levels[i];
    output[outCount++] = destination;
    for (int i = 0; i < nlevels; i++)
        if (levels[i].position > position)
            output[outCount++] = levels[i];
    if (recycle && ((IvfflatOptions *) index->rd_options)->recycle_metadata)
        RememberObsoleteMetadata(index, &meta, levels, nlevels, output, outCount, &pool);
    if (!vacuum)
    {
        buffer.component = 2 * generation + 1;
        buffer.root = DliCreateMutableBuffer(index, buffer.component, meta.dimensions);
    }
    root = DliWriteHierarchy(index, generation, meta.dimensions, output, outCount, &buffer);
    metadataMs = EndPhase(&stage);
    if (recycle)
    {
        if (pool.used != pool.reserved)
            elog(ERROR, "temporal DLI posting reservation was not fully consumed");
        DliRecycleFault("before_selector");
    }
    PublishGeneration(index, generation, root);
    selectorMs = EndPhase(&stage);
    if (recycle)
    {
        XLogRecPtr wal = GetXLogInsertRecPtr();

        DliRecycleFault("before_retirement");
        /* These grants are atomic with the selector, but remain ineligible
         * to any further publication in this top-level transaction. */
        DliRecordRetiredPostings(index, generation, &pool);
        retirementWal = GetXLogInsertRecPtr() - wal;
        DliRecycleFault("after_retirement");
        retirementMs = EndPhase(&stage);
    }
    before = RelationGetNumberOfBlocks(index) - before;
    for (int i = 0; i < PG_SHA256_DIGEST_LENGTH; i++)
        snprintf(modelHash + 2 * i, 3, "%02x", (unsigned int) destination.modelDigest[i]);
    index_close(index, NoLock);
    table_close(heap, NoLock);
    PG_RETURN_DATUM(DirectFunctionCall1(jsonb_in, CStringGetDatum(psprintf(
        "{\"published\":true,\"generation\":%lld,\"target_level\":%d,\"buckets\":%d,"
        "\"entries\":%lld,\"assigned\":%lld,\"model_reused\":%s,\"model_root\":%u,"
        "\"model_sha256\":\"%s\",\"new_pages\":%lld,\"retained_levels\":%d,"
        "\"retained_entries_copied\":%lld,\"posting_pages_reused\":%lld,\"posting_pages_retired\":%d,"
        "\"buffer_posting_pages_reused\":%lld,\"buffer_anchor_pages_reused\":%lld,\"metadata_pages_reused\":%lld,\"posting_pool_wal_bytes\":%llu,\"native_wall_ms\":{\"reserve_postings\":%.6f,\"record_retirement\":%.6f,"
        "\"lock_acquire\":%.6f,\"hierarchy\":%.6f,\"source_count\":%.6f,\"model_write_load\":%.6f,"
        "\"routing_and_collect\":%.6f,\"seal_with_wal\":%.6f,\"directory_and_hierarchy\":%.6f,"
        "\"selector\":%.6f}}", (long long) generation, position + 1, buckets,
        (long long) destination.rows, (long long) merge.assigned, reuse ? "true" : "false",
        destination.modelRoot, modelHash, (long long) before, outCount - 1,
        (long long) (destination.rows - merge.assigned), (long long) pool.used, pool.nretired,
        (long long) pool.bufferUsed, (long long) pool.anchorUsed, (long long) pool.metadataUsed,
        (unsigned long long) (reserveWal + retirementWal), reserveMs, retirementMs, lockMs, hierarchyMs, countMs,
        modelMs, assignMs, sealMs, metadataMs, selectorMs))));
}

/* The scheduler opts into threshold rebuild explicitly. Ordinary VACUUM
 * retains its current AM callback and does not acquire publication locks. */
FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_vacuum_temporal);
Datum
dli_vacuum_temporal(PG_FUNCTION_ARGS)
{
    return MaintainTemporal(fcinfo, false, NULL, true);
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_compact_temporal);
Datum
dli_compact_temporal(PG_FUNCTION_ARGS)
{
    return MaintainTemporal(fcinfo, false, NULL, false);
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_temporal_training);
Datum
dli_temporal_training(PG_FUNCTION_ARGS)
{
    return MaintainTemporal(fcinfo, true, NULL, false);
}

/* The target-list form uses ValuePerCall via ProjectSet. Avoid a FROM
 * function scan, whose executor can materialize the complete result. */
FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_temporal_training_stream);
Datum
dli_temporal_training_stream(PG_FUNCTION_ARGS)
{
    FuncCallContext *call;
    DliTrainingStream *stream;
    bytea *frame;
    Size bytes;

    if (SRF_IS_FIRSTCALL())
    {
        MemoryContext old;

        call = SRF_FIRSTCALL_INIT();
        old = MemoryContextSwitchTo(call->multi_call_memory_ctx);
        stream = palloc0_object(DliTrainingStream);
        stream->context = call->multi_call_memory_ctx;
        call->user_fctx = stream;
        MemoryContextSwitchTo(old);
        (void) MaintainTemporal(fcinfo, true, stream, false);
        fcinfo->isnull = false;
    }
    call = SRF_PERCALL_SETUP();
    stream = call->user_fctx;
    if (stream->file == NULL)
        SRF_RETURN_DONE(call);
    if (call->call_cntr == 0)
    {
        bytes = sizeof(stream->header);
        frame = palloc(VARHDRSZ + bytes);
        memcpy(VARDATA(frame), stream->header, bytes);
    }
    else if (stream->remaining > 0)
    {
        int64 rows = Min(stream->remaining, (4 * 1024 * 1024) / stream->width);

        bytes = rows * stream->width;
        frame = palloc(VARHDRSZ + bytes);
        BufFileReadExact(stream->file, VARDATA(frame), bytes);
        stream->remaining -= rows;
    }
    else
    {
        bytes = sizeof(stream->footer) + sizeof(stream->digest);
        frame = palloc(VARHDRSZ + bytes);
        memcpy(VARDATA(frame), stream->footer, sizeof(stream->footer));
        memcpy(VARDATA(frame) + sizeof(stream->footer), stream->digest, sizeof(stream->digest));
        BufFileClose(stream->file);
        stream->file = NULL;
    }
    SET_VARSIZE(frame, VARHDRSZ + bytes);
    SRF_RETURN_NEXT(call, PointerGetDatum(frame));
}

/* The external maintainer can detect real work without acquiring a lock that
 * blocks writers. The compactor always rechecks the threshold under its
 * maintenance locks, so reading this diagnostic never reserves a buffer. */
FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_temporal_status);
Datum
dli_temporal_status(PG_FUNCTION_ARGS)
{
    Oid oid = PG_GETARG_OID(0);
    Relation index = index_open(oid, AccessShareLock);
    DliServingMeta meta;
    DliBufferRoot buffer;
    int levels;
    int64 entries = 0;
    int64 slots;

    if (!DliTemporalOption(index) || !object_ownercheck(RelationRelationId, oid, GetUserId()))
        elog(ERROR, "expected an owned temporal DLI index");
    meta = ReadCurrent(index);
    pfree(DliReadHierarchy(index, meta.root, meta.generation, meta.dimensions, &levels, &buffer));
    slots = DliVisitMutableBuffer(index, buffer.root, buffer.component, meta.dimensions, CountLive, &entries);
    index_close(index, AccessShareLock);
    PG_RETURN_DATUM(DirectFunctionCall1(jsonb_in, CStringGetDatum(psprintf(
        "{\"generation\":%lld,\"levels\":%d,\"buffer_slots\":%lld,"
        "\"buffer_entries\":%lld,\"buffer_capacity\":%d,\"ready\":%s}",
        (long long) meta.generation, levels, (long long) slots, (long long) entries,
        DLI_BUFFER_CAPACITY, entries >= DLI_BUFFER_CAPACITY ? "true" : "false"))));
}

typedef enum DliCensusKind
{
    DLI_CENSUS_META,
    DLI_CENSUS_HIERARCHY,
    DLI_CENSUS_BUFFER,
    DLI_CENSUS_MODEL,
    DLI_CENSUS_DIRECTORY,
    DLI_CENSUS_POSTINGS,
    DLI_CENSUS_FALLBACK,
    DLI_CENSUS_REUSABLE,
    DLI_CENSUS_PENDING,
    DLI_CENSUS_KIND_COUNT
} DliCensusKind;

typedef struct DliCensus
{
    BlockNumber blocks;
    uint8 *seen;
    DliCensusKind kind;
    int64 counts[DLI_CENSUS_KIND_COUNT];
} DliCensus;

static void
MarkCensusBlock(BlockNumber block, void *context)
{
    DliCensus *census = context;
    uint8 bit = 1 << (block % 8);

    if (block >= census->blocks || (census->seen[block / 8] & bit) != 0)
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED),
                        errmsg("temporal DLI census found duplicate or invalid block %u", block)));
    census->seen[block / 8] |= bit;
    census->counts[census->kind]++;
}

static void
CensusHierarchy(Relation index, const DliServingMeta *meta, DliCensus *census, bool fallback)
{
    DliBufferRoot buffer;
    DliLevelRoot *levels;
    int nlevels;

    levels = DliReadHierarchy(index, meta->root, meta->generation, meta->dimensions, &nlevels, &buffer);
    census->kind = fallback ? DLI_CENSUS_FALLBACK : DLI_CENSUS_HIERARCHY;
    MarkCensusBlock(meta->root, census);
    census->kind = fallback ? DLI_CENSUS_FALLBACK : DLI_CENSUS_BUFFER;
    DliVisitMutablePages(index, buffer.root, buffer.component, meta->dimensions, MarkCensusBlock, census);
    for (int position = 0; position < nlevels; position++)
    {
        DliLevelRoot *level = &levels[position];
        DliBucketRoot *buckets;
        LmiModel *model;
        DliPostingKey key = {0};

        census->kind = fallback ? DLI_CENSUS_FALLBACK : DLI_CENSUS_MODEL;
        model = DliReadLevelModelWithPages(index, meta->dimensions, level, MarkCensusBlock, census);
        pfree(model);
        census->kind = fallback ? DLI_CENSUS_FALLBACK : DLI_CENSUS_DIRECTORY;
        buckets = DliReadLevelDirectoryWithPages(index, meta->dimensions, level, MarkCensusBlock, census);
        census->kind = fallback ? DLI_CENSUS_FALLBACK : DLI_CENSUS_POSTINGS;
        key.component = level->component;
        memcpy(key.model, level->modelDigest, sizeof(key.model));
        for (int bucket = 0; bucket < level->buckets; bucket++)
        {
            key.bucket = bucket;
            if (DliVisitPostingPages(index, &key, buckets[bucket].root, meta->dimensions,
                                     MarkCensusBlock, census) != buckets[bucket].rows)
                ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED),
                                errmsg("temporal DLI census found a posting count mismatch")));
        }
        pfree(buckets);
    }
    pfree(levels);
}

static void
MarkReusableBlock(BlockNumber block, void *context)
{
    DliCensus *census = context;

    census->kind = DLI_CENSUS_REUSABLE;
    MarkCensusBlock(block, census);
}

static void
MarkPendingRetirement(BlockNumber block, void *context)
{
    DliCensus *census = context;

    census->kind = DLI_CENSUS_PENDING;
    MarkCensusBlock(block, census);
}

/* This is a protected reachability measurement. Unclassified pages have no
 * precise retirement or allocation provenance in the current format. */
FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_temporal_page_census);
Datum
dli_temporal_page_census(PG_FUNCTION_ARGS)
{
    Oid oid = PG_GETARG_OID(0);
    Oid heapOid;
    Relation heap;
    Relation index;
    DliServingMeta fallback;
    DliServingMeta current;
    DliCensus census = {0};
    int64 accounted = 0;

    if (!object_ownercheck(RelationRelationId, oid, GetOuterUserId()))
        elog(ERROR, "expected an owned temporal DLI index");
    heapOid = IndexGetRelation(oid, false);
    heap = table_open(heapOid, ShareLock);
    index = index_open(oid, AccessExclusiveLock);
    if (!DliTemporalOption(index) || IndexGetRelation(oid, false) != heapOid ||
        !object_ownercheck(RelationRelationId, oid, GetOuterUserId()))
        elog(ERROR, "expected an owned temporal DLI index");

    fallback = ReadMeta(index);
    current = ReadCurrent(index);
    census.blocks = RelationGetNumberOfBlocks(index);
    census.seen = palloc0(((Size) census.blocks + 7) / 8);
    census.kind = DLI_CENSUS_META;
    MarkCensusBlock(0, &census);
    CensusHierarchy(index, &current, &census, false);
    if (current.root != fallback.root)
        CensusHierarchy(index, &fallback, &census, true);
    if (OidIsValid(get_relname_relid("temporal_posting_pool", get_namespace_oid("dli_research", false))))
    {
        if (IsolationUsesXactSnapshot())
            elog(ERROR, "temporal DLI posting pool census requires READ COMMITTED");
        DliCensusPostingPool(index, current.generation, MarkReusableBlock, MarkPendingRetirement, &census);
    }
    for (int kind = 0; kind < DLI_CENSUS_KIND_COUNT; kind++)
        accounted += census.counts[kind];

    index_close(index, AccessExclusiveLock);
    table_close(heap, ShareLock);
    PG_RETURN_DATUM(DirectFunctionCall1(jsonb_in, CStringGetDatum(psprintf(
        "{\"generation\":%lld,\"block_bytes\":%d,\"main_pages\":%u,"
        "\"metapage_pages\":%lld,\"active_hierarchy_pages\":%lld,\"active_buffer_pages\":%lld,"
        "\"active_model_pages\":%lld,\"active_directory_pages\":%lld,\"active_posting_pages\":%lld,"
        "\"fallback_pages\":%lld,\"unclassified_unreachable_pages\":%lld,\"reusable_pages\":%lld,\"pending_retired_pages\":%lld}",
        (long long) current.generation, BLCKSZ, census.blocks,
        (long long) census.counts[DLI_CENSUS_META], (long long) census.counts[DLI_CENSUS_HIERARCHY],
        (long long) census.counts[DLI_CENSUS_BUFFER], (long long) census.counts[DLI_CENSUS_MODEL],
        (long long) census.counts[DLI_CENSUS_DIRECTORY], (long long) census.counts[DLI_CENSUS_POSTINGS],
        (long long) census.counts[DLI_CENSUS_FALLBACK], (long long) (census.blocks - accounted),
        (long long) census.counts[DLI_CENSUS_REUSABLE], (long long) census.counts[DLI_CENSUS_PENDING]))));
}

/* Count physical slots and non-tombstone TIDs in the current graph.
 * Heap MVCC can hide non-tombstoned TIDs. Shift reconciles with the heap. */
FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_temporal_bucket_census);
Datum
dli_temporal_bucket_census(PG_FUNCTION_ARGS)
{
    Oid oid = PG_GETARG_OID(0);
    Oid heapOid;
    Relation heap;
    Relation index;
    DliServingMeta meta;
    DliBufferRoot buffer;
    DliLevelRoot *levels;
    int nlevels;
    int64 bufferLive = 0;
    int64 bufferSlots = 0;
    StringInfoData report;

    if (!object_ownercheck(RelationRelationId, oid, GetOuterUserId()))
        elog(ERROR, "expected an owned temporal DLI index");
    /* Match maintenance's lock order and exclude mutation and publication. */
    heapOid = IndexGetRelation(oid, false);
    heap = table_open(heapOid, ShareLock);
    index = index_open(oid, AccessExclusiveLock);
    if (!DliTemporalOption(index) || IndexGetRelation(oid, false) != heapOid ||
        !object_ownercheck(RelationRelationId, oid, GetOuterUserId()))
        elog(ERROR, "expected an owned temporal DLI index");

    meta = ReadCurrent(index);
    levels = DliReadHierarchy(index, meta.root, meta.generation, meta.dimensions,
                              &nlevels, &buffer);
    if (buffer.root != 0)
        bufferSlots = DliVisitMutableBuffer(index, buffer.root, buffer.component,
                                            meta.dimensions, CountLive, &bufferLive);

    initStringInfo(&report);
    appendStringInfo(&report, "{\"generation\":" INT64_FORMAT
                     ",\"buffer_slots\":" INT64_FORMAT ",\"buffer_live\":" INT64_FORMAT
                     ",\"levels\":[", meta.generation, bufferSlots, bufferLive);
    for (int i = 0; i < nlevels; i++)
    {
        const DliLevelRoot *level = &levels[i];
        int64 trackedLive;
        DliBucketRoot *buckets = DliReadTrackedLevelDirectory(index, meta.dimensions, level, &trackedLive);
        DliPostingKey key = {0};
        int64 totalSlots = 0;
        int64 totalLive = 0;

        key.component = level->component;
        memcpy(key.model, level->modelDigest, sizeof(key.model));
        appendStringInfo(&report, "%s{\"level\":%d,\"component\":" INT64_FORMAT
                         ",\"model_component\":" INT64_FORMAT ",\"model_sha256\":\"",
                         i == 0 ? "" : ",", level->position + 1, level->component,
                         level->modelComponent);
        for (int b = 0; b < (int) sizeof(key.model); b++)
            appendStringInfo(&report, "%02x", (unsigned int) key.model[b]);
        appendStringInfoString(&report, "\",\"buckets\":[");
        for (int b = 0; b < level->buckets; b++)
        {
            int64 live = 0;
            int64 slots;

            CHECK_FOR_INTERRUPTS();
            key.bucket = b;
            slots = DliVisitPostings(index, &key, buckets[b].root, meta.dimensions,
                                     CountLive, &live);
            if (slots != buckets[b].rows)
                elog(ERROR, "temporal DLI bucket census disagrees with directory");
            totalSlots += slots;
            totalLive += live;
            appendStringInfo(&report, "%s{\"bucket\":%d,\"root\":%u,\"slots\":"
                             INT64_FORMAT ",\"live\":" INT64_FORMAT "}",
                             b == 0 ? "" : ",", b, buckets[b].root, slots, live);
        }
        if (totalSlots != level->rows || (trackedLive >= 0 && trackedLive != totalLive))
            elog(ERROR, "temporal DLI bucket census disagrees with level population");
        appendStringInfoString(&report, "]}");
        pfree(buckets);
    }
    appendStringInfoString(&report, "]}");
    pfree(levels);
    index_close(index, AccessExclusiveLock);
    table_close(heap, ShareLock);
    PG_RETURN_DATUM(DirectFunctionCall1(jsonb_in, CStringGetDatum(report.data)));
}
