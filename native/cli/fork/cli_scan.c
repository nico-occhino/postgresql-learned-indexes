/* Ordered scans count only visible stored halfvec values toward their budget. */
#include "postgres.h"

#include "access/relscan.h"
#include "access/tableam.h"
#include "executor/tuptable.h"
#include "nodes/pathnodes.h"
#include "pgstat.h"
#include "utils/float.h"
#include "utils/hsearch.h"
#include "utils/memutils.h"
#include "utils/rel.h"
#include "utils/selfuncs.h"
#include "utils/snapmgr.h"

#include "ivfflat.h"
#include "lmi_router.h"
#include "cli_am.h"

typedef struct CliCandidate
{
    ItemPointerData tid;
    double distance;
} CliCandidate;

typedef struct CliScan
{
    MemoryContext context;
    IndexScanDesc scan;
    IndexFetchTableData *fetch;
    TupleTableSlot *slot;
    HTAB *seen;
    Datum query;
    AttrNumber attr;
    CliCandidate *items;
    int capacity;
    int count;
    int cursor;
    bool prepared;
} CliScan;

static uint64
TidKey(ItemPointer tid)
{
    return ((uint64) ItemPointerGetBlockNumber(tid) << 16) | ItemPointerGetOffsetNumber(tid);
}

static void
ScoreVisible(ItemPointer tid, void *opaque)
{
    CliScan *state = opaque;
    IndexScanDesc scan = state->scan;
    ItemPointerData visible = *tid;
    bool again = false;
    bool allDead = false;
    bool duplicate;
    bool isnull;
    Datum datum;
    uint64 key;
    FmgrInfo *distance;

    ExecClearTuple(state->slot);
    if (!table_index_fetch_tuple(state->fetch, &visible, scan->xs_snapshot,
                                 state->slot, &again, &allDead))
        return;
    key = TidKey(&state->slot->tts_tid);
    (void) hash_search(state->seen, &key, HASH_ENTER, &duplicate);
    if (duplicate)
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("duplicate visible TID in CLI candidate buckets")));
    datum = slot_getattr(state->slot, state->attr, &isnull);
    if (isnull)
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("CLI posting points to a null vector")));
    if (state->count == state->capacity)
    {
        /* A full search of more than 67 million rows needs over 1 GB. */
        Size next = Min((Size) state->capacity * 2, (Size) INT_MAX);

        if (next <= state->capacity)
            ereport(ERROR, (errcode(ERRCODE_PROGRAM_LIMIT_EXCEEDED), errmsg("CLI candidate array exceeds the memory limit")));
        state->capacity = next;
        state->items = repalloc_huge(state->items, next * sizeof(*state->items));
    }
    distance = index_getprocinfo(scan->indexRelation, 1, 1);
    /* Preserve the indexed root TID for the executor's ordinary HOT lookup.
     * The duplicate check uses the identity of the visible heap version. */
    state->items[state->count].tid = *tid;
    state->items[state->count++].distance =
        DatumGetFloat8(FunctionCall2Coll(distance, scan->indexRelation->rd_indcollation[0], datum, state->query));
}

static int
CompareCandidates(const void *left, const void *right)
{
    const CliCandidate *a = left;
    const CliCandidate *b = right;
    ItemPointerData atid = a->tid;
    ItemPointerData btid = b->tid;
    uint64 x;
    uint64 y;

    if (a->distance < b->distance)
        return -1;
    if (a->distance > b->distance)
        return 1;
    x = TidKey(&atid);
    y = TidKey(&btid);
    return (x > y) - (x < y);
}

static void
Prepare(CliScan *state)
{
    IndexScanDesc scan = state->scan;
    MemoryContext previous = MemoryContextSwitchTo(state->context);
    CliLoadedGeneration loaded;
    HASHCTL hash = {.keysize = sizeof(uint64), .entrysize = sizeof(uint64), .hcxt = state->context};
    HalfVector *query;
    float *logits;
    LmiRank *rank;
    Datum normalized;
    uint64 physical = 0;
    uint64 tombstones = 0;
    int searched = 0;

    if (!scan->heapRelation || scan->numberOfOrderBys != 1 || scan->numberOfKeys ||
        scan->orderByData[0].sk_flags & SK_ISNULL || !IsMVCCSnapshot(scan->xs_snapshot))
        ereport(ERROR, (errcode(ERRCODE_FEATURE_NOT_SUPPORTED),
                        errmsg("CLI requires a nonnull cosine ORDER BY under an MVCC snapshot")));
    pgstat_count_index_scan(scan->indexRelation);
#if PG_VERSION_NUM >= 180000
    if (scan->instrument)
        scan->instrument->nsearches++;
#endif
    loaded = CliReadServing(scan->indexRelation);
    query = DatumGetHalfVector(scan->orderByData[0].sk_argument);
    CliValidateValue(query, loaded.state.dimensions);
    state->query = PointerGetDatum(query);
    state->attr = scan->indexRelation->rd_index->indkey.values[0];
    state->fetch = table_index_fetch_begin(scan->heapRelation);
    state->slot = table_slot_create(scan->heapRelation, NULL);
    state->seen = hash_create("CLI visible TIDs", 128, &hash, HASH_ELEM | HASH_BLOBS | HASH_CONTEXT);
    state->capacity = 128;
    state->items = palloc_array(CliCandidate, state->capacity);

    normalized = IvfflatNormValue(IvfflatGetTypeInfo(scan->indexRelation),
                                   scan->indexRelation->rd_indcollation[0], state->query);
    logits = LmiPredict(loaded.model, normalized);
    rank = palloc_array(LmiRank, loaded.state.buckets);
    for (int i = 0; i < loaded.state.buckets; i++)
        rank[i] = (LmiRank) {logits[i], i};
    qsort(rank, loaded.state.buckets, sizeof(*rank), LmiRankCompare);
    for (int i = 0; i < loaded.state.buckets && state->count < cliSearchBudget; i++)
    {
        CliPostingCounts counts =
            CliVisitPostings(scan->indexRelation, loaded.chains[rank[i].bucket], ScoreVisible, state);

        physical += counts.slots;
        tombstones += counts.tombstones;
        searched++;
    }
    if (cliTraceSearch)
        elog(NOTICE, "CLI generation=" INT64_FORMAT " logits=%d buckets=%d slots=" UINT64_FORMAT
             " tombstones=" UINT64_FORMAT " visibility_probes=" UINT64_FORMAT " scored=%d",
             loaded.state.generation, loaded.state.buckets, searched, physical, tombstones,
             physical - tombstones, state->count);
    qsort(state->items, state->count, sizeof(*state->items), CompareCandidates);
    ExecDropSingleTupleTableSlot(state->slot);
    table_index_fetch_end(state->fetch);
    state->prepared = true;
    MemoryContextSwitchTo(previous);
}

static IndexScanDesc
Begin(Relation index, int keys, int orderBys)
{
    IndexScanDesc scan = RelationGetIndexScan(index, keys, orderBys);
    CliScan *state = palloc0_object(CliScan);

    state->context = AllocSetContextCreate(CurrentMemoryContext, "CLI ordered scan", ALLOCSET_DEFAULT_SIZES);
    state->scan = scan;
    scan->opaque = state;
    return scan;
}

static void
Rescan(IndexScanDesc scan, ScanKey keys, int nkeys, ScanKey orderBys, int norderbys)
{
    CliScan *state = scan->opaque;

    MemoryContextReset(state->context);
    state->count = state->cursor = 0;
    state->prepared = false;
    if (keys && scan->numberOfKeys)
        memmove(scan->keyData, keys, scan->numberOfKeys * sizeof(ScanKeyData));
    if (orderBys && scan->numberOfOrderBys)
        memmove(scan->orderByData, orderBys, scan->numberOfOrderBys * sizeof(ScanKeyData));
}

static bool
GetTuple(IndexScanDesc scan, ScanDirection direction)
{
    CliScan *state = scan->opaque;

    if (!ScanDirectionIsForward(direction))
        elog(ERROR, "CLI only supports forward scans");
    if (!state->prepared)
        Prepare(state);
    if (state->cursor >= state->count)
        return false;
    scan->xs_heaptid = state->items[state->cursor++].tid;
    scan->xs_recheck = false;
    scan->xs_recheckorderby = false;
    return true;
}

static void
End(IndexScanDesc scan)
{
    CliScan *state = scan->opaque;

    MemoryContextDelete(state->context);
    pfree(state);
    scan->opaque = NULL;
}

static void
CostEstimate(PlannerInfo *root, IndexPath *path, double loopCount, Cost *startup, Cost *total,
             Selectivity *selectivity, double *correlation, double *pages)
{
    GenericCosts costs = {0};

    if (path->indexorderbys == NIL)
    {
        *startup = *total = get_float8_infinity();
        *selectivity = *correlation = *pages = 0;
        return;
    }
    /* Charge startup for collecting and sorting candidates. Planner
     * calibration is a later experiment. */
    genericcostestimate(root, path, loopCount, &costs);
    *startup = *total = costs.indexTotalCost;
    *selectivity = costs.indexSelectivity;
    *correlation = 0;
    *pages = costs.numIndexPages;
}

void
CliInitScanCallbacks(IndexAmRoutine *am)
{
    am->amcostestimate = CostEstimate;
    am->ambeginscan = Begin;
    am->amrescan = Rescan;
    am->amgettuple = GetTuple;
    am->amendscan = End;
}
