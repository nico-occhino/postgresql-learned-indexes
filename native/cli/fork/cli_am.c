/* Serial SQL build and ordinary mutations for a CLI generation. */
#include "postgres.h"

#include "access/nbtree.h"
#include "access/table.h"
#include "access/tableam.h"
#include "catalog/indexing.h"
#include "catalog/namespace.h"
#include "catalog/pg_class_d.h"
#include "catalog/pg_type_d.h"
#include "commands/extension.h"
#include "executor/tuptable.h"
#include "fmgr.h"
#include "miscadmin.h"
#include "port/pg_bswap.h"
#include "storage/bufmgr.h"
#include "utils/acl.h"
#include "utils/builtins.h"
#include "utils/fmgroids.h"
#include "utils/guc.h"
#include "utils/lsyscache.h"
#include "utils/memutils.h"
#include "utils/rel.h"
#include "utils/snapmgr.h"
#include "utils/syscache.h"

#include "ivfflat.h"
#include "lmi_router.h"
#include "cli_am.h"

#define CLI_HEX_LEN (PG_SHA256_DIGEST_LENGTH * 2)

typedef struct CliBuild
{
    LmiModel *model;
    CliPostingChain *chains;
    double indexed;
} CliBuild;

typedef struct CliVacuum
{
    IndexBulkDeleteCallback callback;
    void *context;
    double removed;
} CliVacuum;

static char *buildModel;
static char *buildHeapDigest;
static double buildEntropy;
static int buildBucketMax;
static bool buildImbalance;
int cliSearchBudget;
bool cliTraceSearch;
bool cliCacheModel;

void
CliInit(void)
{
    DefineCustomStringVariable("cli.build_model", "Hexadecimal LMI1 payload for a fresh CLI build.",
                               NULL, &buildModel, NULL, PGC_USERSET, GUC_NOT_IN_SAMPLE, NULL, NULL, NULL);
    DefineCustomStringVariable("cli.build_heap_digest", "Expected sealed heap SHA-256 for a fresh CLI build.",
                               NULL, &buildHeapDigest, NULL, PGC_USERSET, GUC_NOT_IN_SAMPLE, NULL, NULL, NULL);
    DefineCustomRealVariable("cli.build_entropy", "Initial holdout entropy in bits.",
                             NULL, &buildEntropy, 0, 0, 64, PGC_USERSET, 0, NULL, NULL, NULL);
    DefineCustomIntVariable("cli.build_bucket_max", "Maximum live bucket size used for CLI maintenance.",
                            NULL, &buildBucketMax, 1000, 1, INT_MAX, PGC_USERSET, 0, NULL, NULL, NULL);
    DefineCustomBoolVariable("cli.build_imbalance", "Persist the CLI-I rule for a fresh build.",
                             NULL, &buildImbalance, false, PGC_USERSET, 0, NULL, NULL, NULL);
    DefineCustomIntVariable("cli.search_budget", "Soft minimum visible candidates per ordered scan.",
                            NULL, &cliSearchBudget, 2000, 1, INT_MAX, PGC_USERSET, 0, NULL, NULL, NULL);
    DefineCustomBoolVariable("cli.trace_search", "Emit CLI scan work counters.",
                             NULL, &cliTraceSearch, false, PGC_USERSET, 0, NULL, NULL, NULL);
    DefineCustomBoolVariable("cli.cache_model", "Keep the decoded routing model between inserts and scans.",
                             NULL, &cliCacheModel, false, PGC_USERSET, 0, NULL, NULL, NULL);
    MarkGUCPrefixReserved("cli");
}

static Oid
SelectorOid(void)
{
    Oid oid = get_relname_relid("generations", get_namespace_oid("cli_research", false));

    if (!OidIsValid(oid))
        elog(ERROR, "CLI generation selector is missing");
    return oid;
}

static void
SelectorKey(Relation index, Datum *key)
{
    key[0] = ObjectIdGetDatum(RelationGetRelid(index));
    key[1] = ObjectIdGetDatum(index->rd_locator.spcOid);
    key[2] = ObjectIdGetDatum(index->rd_locator.dbOid);
    key[3] = ObjectIdGetDatum(index->rd_locator.relNumber);
}

/* C maintains the private selector even when the table owner is not the
 * extension owner. Row identity always comes from the actual index. */
static void
InsertSelector(Relation index, int64 generation, BlockNumber root)
{
    Relation selector = table_open(SelectorOid(), RowExclusiveLock);
    Datum values[6];
    bool nulls[6] = {false};
    HeapTuple tuple;

    SelectorKey(index, values);
    values[4] = Int64GetDatum(generation);
    values[5] = Int64GetDatum(root);
    tuple = heap_form_tuple(RelationGetDescr(selector), values, nulls);
    CatalogTupleInsert(selector, tuple);
    heap_freetuple(tuple);
    table_close(selector, NoLock);
}

static SysScanDesc
ScanSelector(Relation selector, Relation index)
{
    Oid keyIndex = get_relname_relid("generations_pkey", RelationGetNamespace(selector));
    Datum key[4];
    ScanKeyData keys[4];

    SelectorKey(index, key);
    for (int i = 0; i < lengthof(keys); i++)
        ScanKeyInit(&keys[i], i + 1, BTEqualStrategyNumber, F_OIDEQ, key[i]);
    return systable_beginscan(selector, keyIndex, OidIsValid(keyIndex), SnapshotSelf, lengthof(keys), keys);
}

static HeapTuple
SelectorTuple(SysScanDesc scan)
{
    HeapTuple tuple = systable_getnext(scan);

    if (!HeapTupleIsValid(tuple))
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("CLI index has no current selector")));
    return tuple;
}

static void
ReadSelector(Relation index, int64 *generation, BlockNumber *block)
{
    Relation selector = table_open(SelectorOid(), AccessShareLock);
    SysScanDesc scan = ScanSelector(selector, index);
    HeapTuple tuple = SelectorTuple(scan);
    bool isnull;
    int64 root;

    *generation = DatumGetInt64(heap_getattr(tuple, 5, RelationGetDescr(selector), &isnull));
    if (isnull || *generation < 1)
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("invalid CLI selector generation")));
    root = DatumGetInt64(heap_getattr(tuple, 6, RelationGetDescr(selector), &isnull));
    if (isnull || root <= 0 || root >= InvalidBlockNumber)
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("invalid CLI selector root")));
    systable_endscan(scan);
    table_close(selector, AccessShareLock);
    *block = (BlockNumber) root;
}

CliLoadedGeneration
CliReadCurrent(Relation index)
{
    int64 generation;
    BlockNumber root;

    ReadSelector(index, &generation, &root);
    return CliLoadGeneration(index, generation, root);
}

/* For inserts and scans, which only read the generation. The selector is
 * still read every time, so a publication is seen at once. Generations are
 * immutable and their pages are never reused, so file, generation and root
 * identify one model. */
CliLoadedGeneration
CliReadServing(Relation index)
{
    static MemoryContext context = NULL;
    static RelFileLocator locator;
    static int64 cachedGeneration;
    static BlockNumber cachedRoot;
    static CliLoadedGeneration cached;
    int64 generation;
    BlockNumber root;

    ReadSelector(index, &generation, &root);
    if (!cliCacheModel)
        return CliLoadGeneration(index, generation, root);
    if (context == NULL || !RelFileLocatorEquals(locator, index->rd_locator) ||
        cachedGeneration != generation || cachedRoot != root)
    {
        MemoryContext fresh = AllocSetContextCreate(CacheMemoryContext, "CLI model cache", ALLOCSET_DEFAULT_SIZES);
        MemoryContext previous = MemoryContextSwitchTo(fresh);
        CliLoadedGeneration loaded = CliLoadGeneration(index, generation, root);

        MemoryContextSwitchTo(previous);
        if (context != NULL)
            MemoryContextDelete(context);
        context = fresh;
        locator = index->rd_locator;
        cachedGeneration = generation;
        cachedRoot = root;
        cached = loaded;
    }
    return cached;
}

void
CliSwitchSelector(Relation index, int64 generation, BlockNumber root)
{
    Relation selector = table_open(SelectorOid(), RowExclusiveLock);
    SysScanDesc scan = ScanSelector(selector, index);
    HeapTuple current = heap_copytuple(SelectorTuple(scan));
    HeapTuple replacement;
    Datum values[6] = {0};
    bool nulls[6] = {false};
    bool replace[6] = {false, false, false, false, true, true};

    systable_endscan(scan);
    values[4] = Int64GetDatum(generation);
    values[5] = Int64GetDatum(root);
    replacement = heap_modify_tuple(current, RelationGetDescr(selector), values, nulls, replace);
    CatalogTupleUpdate(selector, &current->t_self, replacement);
    heap_freetuple(replacement);
    heap_freetuple(current);
    table_close(selector, NoLock);
}

void
CliValidateValue(const HalfVector *value, int dimensions)
{
    bool nonzero = false;

    if (value->dim != dimensions)
        ereport(ERROR, (errcode(ERRCODE_DATA_EXCEPTION), errmsg("CLI halfvec dimension mismatch")));
    for (int i = 0; i < dimensions; i++)
    {
        float element = HalfToFloat4(value->x[i]);

        if (!isfinite(element))
            ereport(ERROR, (errcode(ERRCODE_DATA_EXCEPTION), errmsg("CLI requires finite halfvec values")));
        nonzero |= element != 0;
    }
    if (!nonzero)
        ereport(ERROR, (errcode(ERRCODE_DATA_EXCEPTION), errmsg("CLI requires nonzero halfvec values")));
}

static void
ShaUpdate(pg_cryptohash_ctx *sha, const void *bytes, Size length)
{
    if (pg_cryptohash_update(sha, bytes, length))
        elog(ERROR, "could not hash CLI heap input");
}

static void
HashWord(pg_cryptohash_ctx *sha, uint32 value)
{
    value = pg_hton32(value);
    ShaUpdate(sha, &value, sizeof(value));
}

char *
CliHeapDigest(Relation heap, AttrNumber attr, Snapshot snapshot, int64 *population)
{
    int dimensions = TupleDescAttr(RelationGetDescr(heap), attr - 1)->atttypmod;
    pg_cryptohash_ctx *sha = pg_cryptohash_create(PG_SHA256);
    unsigned char digest[PG_SHA256_DIGEST_LENGTH];
    char *hex = palloc(CLI_HEX_LEN + 1);
    TableScanDesc scan;
    TupleTableSlot *slot;

    if (pg_cryptohash_init(sha))
        elog(ERROR, "could not initialize CLI heap digest");
    ShaUpdate(sha, "CLI-HEAP-1", 10);
    HashWord(sha, RelationGetRelid(heap));
    HashWord(sha, heap->rd_locator.spcOid);
    HashWord(sha, heap->rd_locator.dbOid);
    HashWord(sha, heap->rd_locator.relNumber);
    HashWord(sha, attr);
    HashWord(sha, dimensions);
    /* A synchronized scan may start at a different page. Hash in TID order. */
    scan = table_beginscan_strat(heap, snapshot, 0, NULL, false, false);
    slot = table_slot_create(heap, NULL);
    *population = 0;
    while (table_scan_getnextslot(scan, ForwardScanDirection, slot))
    {
        bool isnull;
        Datum datum = slot_getattr(slot, attr, &isnull);
        HalfVector *value;

        if (isnull)
            ereport(ERROR, (errcode(ERRCODE_NULL_VALUE_NOT_ALLOWED), errmsg("CLI requires nonnull halfvec values")));
        value = DatumGetHalfVector(datum);
        CliValidateValue(value, dimensions);
        HashWord(sha, ItemPointerGetBlockNumber(&slot->tts_tid));
        HashWord(sha, ItemPointerGetOffsetNumber(&slot->tts_tid));
        for (int i = 0; i < dimensions; i++)
        {
            uint16 bits;

            memcpy(&bits, &value->x[i], sizeof(bits));
            bits = pg_hton16(bits);
            ShaUpdate(sha, &bits, sizeof(bits));
        }
        if ((Pointer) value != DatumGetPointer(datum))
            pfree(value);
        (*population)++;
    }
    ExecDropSingleTupleTableSlot(slot);
    table_endscan(scan);
    if (pg_cryptohash_final(sha, digest, sizeof(digest)))
        elog(ERROR, "could not finalize CLI heap digest");
    pg_cryptohash_free(sha);
    for (int i = 0; i < sizeof(digest); i++)
        snprintf(hex + 2 * i, 3, "%02x", digest[i]);
    return hex;
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(cli_heap_digest);
Datum
cli_heap_digest(PG_FUNCTION_ARGS)
{
    Oid oid = PG_GETARG_OID(0);
    Relation heap;
    AttrNumber attr;
    Oid halfvec;
    int64 population;
    char *digest;

    if (!object_ownercheck(RelationRelationId, oid, GetUserId()))
        aclcheck_error(ACLCHECK_NOT_OWNER, OBJECT_TABLE, get_rel_name(oid));
    heap = table_open(oid, AccessShareLock);
    attr = get_attnum(oid, NameStr(*PG_GETARG_NAME(1)));
    halfvec = GetSysCacheOid2(TYPENAMENSP, Anum_pg_type_oid, CStringGetDatum("halfvec"),
                              ObjectIdGetDatum(get_extension_schema(get_extension_oid("vector", false))));
    if (!OidIsValid(halfvec) || attr <= 0 || heap->rd_rel->relkind != RELKIND_RELATION ||
        TupleDescAttr(RelationGetDescr(heap), attr - 1)->atttypid != halfvec ||
        TupleDescAttr(RelationGetDescr(heap), attr - 1)->atttypmod < 1)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("CLI requires a fixed halfvec heap column")));
    digest = CliHeapDigest(heap, attr, GetActiveSnapshot(), &population);
    table_close(heap, AccessShareLock);
    PG_RETURN_TEXT_P(cstring_to_text(digest));
}

static void
AppendToBucket(Relation index, LmiModel *model, const CliPostingChain *chains,
       Datum datum, bool isnull, ItemPointer tid)
{
    HalfVector *value;
    Datum normalized;
    int ordinal;

    if (isnull)
        ereport(ERROR, (errcode(ERRCODE_NULL_VALUE_NOT_ALLOWED), errmsg("CLI requires nonnull halfvec values")));
    value = DatumGetHalfVector(datum);
    CliValidateValue(value, model->dims);
    normalized = IvfflatNormValue(IvfflatGetTypeInfo(index), index->rd_indcollation[0],
                                   PointerGetDatum(value));
    ordinal = LmiAssign(model, normalized);
    CliAppendPosting(index, chains[ordinal], tid);
    if (DatumGetPointer(normalized) != (Pointer) value)
        pfree(DatumGetPointer(normalized));
    if ((Pointer) value != DatumGetPointer(datum))
        pfree(value);
}

static void
BuildPosting(Relation index, ItemPointer tid, Datum *values, bool *isnull,
             bool tupleIsAlive, void *context)
{
    CliBuild *build = context;

    /* Core also supplies near-dead versions still needed by old snapshots. */
    AppendToBucket(index, build->model, build->chains, values[0], isnull[0], tid);
    build->indexed++;
}

static IndexBuildResult *
Build(Relation heap, Relation index, IndexInfo *info)
{
    CliGeneration state = {0};
    CliBuild build = {0};
    unsigned char *raw;
    Size modelBytes;
    int64 population;
    int64 buckets;
    int64 samples;
    IndexBuildResult *result;
    BlockNumber root;

    if (info->ii_Concurrent || info->ii_Expressions != NIL || info->ii_Predicate != NIL ||
        index->rd_rel->relpersistence != RELPERSISTENCE_PERMANENT ||
        heap->rd_rel->relkind != RELKIND_RELATION || !LmiHalfInput(IvfflatGetTypeInfo(index)))
        ereport(ERROR, (errcode(ERRCODE_FEATURE_NOT_SUPPORTED),
                        errmsg("CLI requires a logged serial build on one plain halfvec heap column")));
    if (!buildModel || !*buildModel || !buildHeapDigest || strlen(buildHeapDigest) != CLI_HEX_LEN)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                        errmsg("set cli.build_model and cli.build_heap_digest for a fresh CLI build")));
    state.dimensions = TupleDescAttr(RelationGetDescr(index), 0)->atttypmod;
    if (state.dimensions < 1 || state.dimensions > IVFFLAT_MAX_DIM)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("CLI requires a fixed halfvec dimension")));
    if (strcmp(CliHeapDigest(heap, info->ii_IndexAttrNumbers[0], GetLatestSnapshot(), &population),
               buildHeapDigest) != 0)
        ereport(ERROR, (errcode(ERRCODE_OBJECT_NOT_IN_PREREQUISITE_STATE),
                        errmsg("sealed heap input changed before CLI build")));
    if (population <= 0 || population > PG_INT64_MAX / 2)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("invalid CLI build population")));
    buckets = Max(2, 2 * population / buildBucketMax);
    if (buckets > IVFFLAT_MAX_LISTS)
        ereport(ERROR, (errcode(ERRCODE_PROGRAM_LIMIT_EXCEEDED), errmsg("too many initial CLI buckets")));
    samples = Min(population, buckets * buildBucketMax / 10);
    if (samples < buckets || samples == population)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("CLI build lacks a valid sample and holdout")));
    modelBytes = strlen(buildModel);
    if (modelBytes % 2 || modelBytes / 2 > LMI_MAX_BYTES)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("invalid CLI build model length")));
    raw = palloc(modelBytes / 2);
    modelBytes = hex_decode(buildModel, modelBytes, (char *) raw);
    state.generation = 1;
    state.buckets = state.bucketsLast = state.nextBucket = buckets;
    state.bucketMax = buildBucketMax;
    state.initialEntropy = buildEntropy;
    state.imbalance = buildImbalance;
    build.model = CliDecodeModel(raw, modelBytes, state.dimensions, state.buckets);
    if (build.model->hidden == 0 && (state.imbalance || state.initialEntropy != 0))
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("C-CLI only supports growth triggering")));
    build.model->half_input = true;

    CliInitMetapage(index, state.dimensions);
    build.chains = palloc_array(CliPostingChain, state.buckets);
    for (int i = 0; i < state.buckets; i++)
        build.chains[i] = CliCreatePostingChain(index, i);
    result = palloc_object(IndexBuildResult);
    result->heap_tuples = table_index_build_scan(heap, index, info, false, true, BuildPosting, &build, NULL);
    result->index_tuples = build.indexed;
    root = CliStoreGeneration(index, &state, build.chains, raw, modelBytes);
    InsertSelector(index, state.generation, root);
    return result;
}

static void
BuildEmpty(Relation index)
{
    ereport(ERROR, (errcode(ERRCODE_FEATURE_NOT_SUPPORTED), errmsg("CLI requires a logged index")));
}

static bool
Insert(Relation index, Datum *values, bool *isnull, ItemPointer tid,
       Relation heap, IndexUniqueCheck unique, bool unchanged, IndexInfo *info)
{
    MemoryContext scratch = AllocSetContextCreate(CurrentMemoryContext, "CLI insertion", ALLOCSET_DEFAULT_SIZES);
    MemoryContext previous = MemoryContextSwitchTo(scratch);
    CliLoadedGeneration loaded = CliReadServing(index);

    AppendToBucket(index, loaded.model, loaded.chains, values[0], isnull[0], tid);
    MemoryContextSwitchTo(previous);
    MemoryContextDelete(scratch);
    return false;
}

static bool
PruneTid(ItemPointer tid, void *opaque)
{
    CliVacuum *vacuum = opaque;

    if (!vacuum->callback(tid, vacuum->context))
        return false;
    vacuum->removed++;
    return true;
}

static IndexBulkDeleteResult *
BulkDelete(IndexVacuumInfo *info, IndexBulkDeleteResult *stats,
           IndexBulkDeleteCallback callback, void *context)
{
    MemoryContext scratch;
    MemoryContext previous;
    CliLoadedGeneration loaded;
    CliVacuum vacuum = {callback, context, 0};

    if (stats == NULL)
        stats = palloc0_object(IndexBulkDeleteResult);
    scratch = AllocSetContextCreate(CurrentMemoryContext, "CLI vacuum", ALLOCSET_DEFAULT_SIZES);
    previous = MemoryContextSwitchTo(scratch);
    loaded = CliReadCurrent(info->index);
    stats->num_index_tuples = 0;
    for (int i = 0; i < loaded.state.buckets; i++)
    {
        CliPostingCounts counts = CliPrunePostings(info->index, loaded.chains[i], PruneTid, &vacuum);

        stats->num_index_tuples += counts.slots - counts.tombstones;
    }
    stats->tuples_removed += vacuum.removed;
    stats->estimated_count = true;
    MemoryContextSwitchTo(previous);
    MemoryContextDelete(scratch);
    return stats;
}

static IndexBulkDeleteResult *
VacuumCleanup(IndexVacuumInfo *info, IndexBulkDeleteResult *stats)
{
    if (stats != NULL)
        stats->num_pages = RelationGetNumberOfBlocks(info->index);
    return stats;
}

extern Datum ivfflathandler(PG_FUNCTION_ARGS);
FUNCTION_PREFIX PG_FUNCTION_INFO_V1(cli_handler);
Datum
cli_handler(PG_FUNCTION_ARGS)
{
    IndexAmRoutine *am = (IndexAmRoutine *) DatumGetPointer(ivfflathandler(fcinfo));

    am->amcanbuildparallel = false;
    am->amparallelvacuumoptions = 0;
    am->ambuild = Build;
    am->ambuildempty = BuildEmpty;
    am->aminsert = Insert;
    am->ambulkdelete = BulkDelete;
    am->amvacuumcleanup = VacuumCleanup;
    am->amoptions = NULL;
    am->ambuildphasename = NULL;
    CliInitScanCallbacks(am);
    PG_RETURN_POINTER(am);
}
