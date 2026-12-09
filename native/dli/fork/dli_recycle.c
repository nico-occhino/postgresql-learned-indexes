/* Transactional reservations for already unreachable sealed posting blocks. */
#include "postgres.h"

#include "catalog/pg_type_d.h"
#include "catalog/namespace.h"
#include "executor/spi.h"
#include "miscadmin.h"
#include "utils/array.h"
#include "utils/guc.h"
#include "utils/lsyscache.h"
#include "utils/memutils.h"
#ifdef DLI_RECLAIM_TEST_FAULTS
#include "utils/wait_event.h"
#endif

#include "ivfflat.h"
#include "lmi_router.h"
#include "dli_directory.h"
#include "dli_recycle.h"

#define POOL_KEY "index_oid=$1 AND physical_file=$2"
#define ELIGIBLE POOL_KEY " AND retired_xid<>pg_current_xact_id()"

static int64
RequiredBigint(HeapTuple tuple, TupleDesc desc, int column)
{
    bool isnull;
    Datum data = SPI_getbinval(tuple, desc, column, &isnull);

    if (isnull)
        elog(ERROR, "null in temporal DLI posting pool");
    return DatumGetInt64(data);
}

int64
DliNewRecycleComponent(void)
{
    int64 component;

    if (SPI_connect() != SPI_OK_CONNECT ||
        SPI_execute("SELECT nextval('dli_research.temporal_recycle_component')", false, 1) != SPI_OK_SELECT ||
        SPI_processed != 1)
        elog(ERROR, "could not allocate a temporal DLI physical component");
    component = RequiredBigint(SPI_tuptable->vals[0], SPI_tuptable->tupdesc, 1);
    if (SPI_finish() != SPI_OK_FINISH || component < DLI_RECYCLE_COMPONENT_MIN)
        elog(ERROR, "invalid temporal DLI physical component");
    return component;
}

void
DliRecycleFault(const char *stage)
{
#ifdef DLI_RECLAIM_TEST_FAULTS
    const char *configured = GetConfigOptionByName("dli_reclaim_test.pause", NULL, true);

    if (configured != NULL && strcmp(configured, stage) == 0)
    {
        pgstat_report_wait_start(PG_WAIT_EXTENSION);
        for (;;)
        {
            CHECK_FOR_INTERRUPTS();
            pg_usleep(100000L);
        }
    }
#endif
}

void
DliReservePostingPages(Relation index, int64 generation, int64 wanted, DliRecycle *pool)
{
    Oid types[] = {OIDOID, OIDOID, INT8OID, INT8OID};
    Datum values[] = {ObjectIdGetDatum(RelationGetRelid(index)),
                      ObjectIdGetDatum(index->rd_locator.relNumber), Int64GetDatum(wanted + 1), 0};
    BlockNumber blocks = RelationGetNumberOfBlocks(index);
    int64 previousEnd = 0;
    uint64 returned;
    DliRecycleRange last = {0};
    int64 finalEnd = 0;
    int64 finalFirst = 0;

    Oid catalog = get_relname_relid("temporal_posting_pool",
                                     get_namespace_oid("dli_research", false));

    pool->typedGrants = OidIsValid(catalog) && get_attnum(catalog, "buffer_anchor") != InvalidAttrNumber;
    pool->metadataGrants = pool->typedGrants && get_attnum(catalog, "metadata_kind") != InvalidAttrNumber;
    if (SPI_connect() != SPI_OK_CONNECT)
        elog(ERROR, "could not open temporal DLI posting pool");
    /* A new main fork cannot inherit permissions from a previous physical
     * incarnation. The selector and page headers also bind the file. */
    if (generation == 1 &&
        SPI_execute_with_args("DELETE FROM dli_research.temporal_posting_pool WHERE index_oid=$1",
                              1, types, values, NULL, false, 0) != SPI_OK_DELETE)
        elog(ERROR, "could not initialize temporal DLI posting pool");

    /* Use a fresh SPI snapshot after waiting on the exclusive index lock.
     * In particular, the outer statement snapshot can precede that wait. */
    if (SPI_execute_with_args(
            pool->metadataGrants ?
            "SELECT first_block,end_block,retired_component,retired_generation,buffer_anchor,metadata_kind "
            "FROM dli_research.temporal_posting_pool WHERE " ELIGIBLE " ORDER BY first_block LIMIT $3" :
            pool->typedGrants ?
            "SELECT first_block,end_block,retired_component,retired_generation,buffer_anchor,0::bigint "
            "FROM dli_research.temporal_posting_pool WHERE " ELIGIBLE " ORDER BY first_block LIMIT $3" :
            "SELECT first_block,end_block,retired_component,retired_generation,false,0::bigint "
            "FROM dli_research.temporal_posting_pool WHERE " ELIGIBLE " ORDER BY first_block LIMIT $3",
            3, types, values, NULL, false, 0) != SPI_OK_SELECT)
        elog(ERROR, "could not read temporal DLI posting pool");
    returned = SPI_processed;
    if (returned > 0)
        pool->ranges = SPI_palloc(sizeof(DliRecycleRange) * returned);
    for (uint64 i = 0; i < returned; i++)
    {
        HeapTuple tuple = SPI_tuptable->vals[i];
        TupleDesc desc = SPI_tuptable->tupdesc;
        int64 first = RequiredBigint(tuple, desc, 1);
        int64 end = RequiredBigint(tuple, desc, 2);
        int64 component = RequiredBigint(tuple, desc, 3);
        int64 retiredGeneration = RequiredBigint(tuple, desc, 4);
        bool isnull;
        bool anchor = DatumGetBool(SPI_getbinval(tuple, desc, 5, &isnull));
        int64 metadataKind = RequiredBigint(tuple, desc, 6);
        int64 take;

        if (first <= 0 || first < previousEnd || end <= first || end > blocks ||
            component <= 0 || retiredGeneration < 2 || retiredGeneration > generation ||
            isnull || (anchor && end - first != 1) ||
            metadataKind < 0 || metadataKind > DLI_LEVEL_MODEL || (anchor && metadataKind != 0))
            elog(ERROR, "inconsistent temporal DLI posting pool extent");
        previousEnd = end;

        /* Validate one extent after the reserved prefix, so an overlapping
         * neighbor cannot leave part of the same block available. */
        if (pool->reserved == wanted)
            break;
        take = Min(wanted - pool->reserved, end - first);
        last = (DliRecycleRange) {(BlockNumber) first, (BlockNumber) (first + take), component, retiredGeneration, anchor, (int) metadataKind};
        pool->ranges[pool->count++] = last;
        pool->reserved += take;
        finalFirst = first;
        finalEnd = end;
    }
    if (pool->count > 0)
    {
        bool split = last.end < finalEnd;
        int deleted = pool->count - (split ? 1 : 0);

        if (deleted > 0)
        {
            values[2] = Int64GetDatum(finalFirst - (split ? 1 : 0));
            if (SPI_execute_with_args("DELETE FROM dli_research.temporal_posting_pool WHERE " ELIGIBLE
                                      " AND first_block<=$3",
                                      3, types, values, NULL, false, 0) != SPI_OK_DELETE ||
                SPI_processed != deleted)
                elog(ERROR, "temporal DLI posting reservation changed");
        }
        DliRecycleFault("reservation_write");
        if (split)
        {
            values[2] = Int64GetDatum(finalFirst);
            values[3] = Int64GetDatum(last.end);
            if (SPI_execute_with_args("UPDATE dli_research.temporal_posting_pool SET first_block=$4 WHERE "
                                      ELIGIBLE " AND first_block=$3",
                                      4, types, values, NULL, false, 0) != SPI_OK_UPDATE ||
                SPI_processed != 1)
                elog(ERROR, "temporal DLI posting reservation split changed");
        }
    }
    if (SPI_finish() != SPI_OK_FINISH)
        elog(ERROR, "could not close temporal DLI posting pool");
}

BlockNumber
DliTakePostingPage(DliRecycle *pool, int64 *component, int64 *generation, bool *anchor,
                   int *metadataKind)
{
    DliRecycleRange *range;
    BlockNumber block;

    if (pool == NULL || pool->cursor == pool->count)
        return InvalidBlockNumber;
    range = &pool->ranges[pool->cursor];
    *component = range->component;
    *generation = range->generation;
    *anchor = range->anchor;
    *metadataKind = range->metadataKind;
    block = range->first++;
    if (range->first == range->end)
        pool->cursor++;
    pool->used++;
    return block;
}

static void
RememberRetired(BlockNumber block, DliRecycle *pool, bool anchor, int metadataKind)
{

    if (pool->nretired == pool->capacity)
    {
        int capacity;

        if (pool->capacity > (int) (MaxAllocSize / sizeof(DliRetiredBlock)) / 2)
            elog(ERROR, "temporal DLI retirement set exceeds the allocator limit");
        capacity = pool->capacity ? pool->capacity * 2 : 1024;

        if (pool->retired)
            pool->retired = repalloc_array(pool->retired, DliRetiredBlock, capacity);
        else
            pool->retired = palloc_array(DliRetiredBlock, capacity);
        pool->capacity = capacity;
    }
    pool->retired[pool->nretired++] = (DliRetiredBlock) {block, pool->sourceComponent, anchor, metadataKind};
}

void
DliRememberRetiredPosting(BlockNumber block, void *context)
{
    RememberRetired(block, context, false, 0);
}

void
DliRememberRetiredAnchor(BlockNumber block, DliRecycle *pool)
{
    if (!pool->typedGrants)
        elog(ERROR, "drained-buffer anchor retirement requires DLI extension 0.9");
    RememberRetired(block, pool, true, 0);
}

void
DliRememberRetiredMetadata(BlockNumber block, DliRecycle *pool, int kind)
{
    if (!pool->metadataGrants || kind < DLI_HIERARCHY || kind > DLI_LEVEL_MODEL)
        elog(ERROR, "metadata retirement requires DLI extension 0.10 and a valid page kind");
    RememberRetired(block, pool, false, kind);
}

static int
CompareRetired(const void *a, const void *b)
{
    BlockNumber left = ((const DliRetiredBlock *) a)->block;
    BlockNumber right = ((const DliRetiredBlock *) b)->block;

    return left < right ? -1 : (left > right ? 1 : 0);
}

void
DliRecordRetiredPostings(Relation index, int64 generation, DliRecycle *pool)
{
    Oid types[] = {OIDOID, OIDOID, INT8OID, INT8ARRAYOID, INT8ARRAYOID, INT8ARRAYOID, BOOLARRAYOID, INT8ARRAYOID};
    Datum values[8] = {ObjectIdGetDatum(RelationGetRelid(index)),
                       ObjectIdGetDatum(index->rd_locator.relNumber), Int64GetDatum(generation)};
    Datum *firsts;
    Datum *ends;
    Datum *components;
    Datum *anchors;
    Datum *metadataKinds;
    int16 elemLength;
    bool elemByVal;
    char elemAlign;
    int groups = 0;

    if (pool->nretired == 0)
        return;
    qsort(pool->retired, pool->nretired, sizeof(DliRetiredBlock), CompareRetired);
    firsts = palloc_array(Datum, pool->nretired);
    ends = palloc_array(Datum, pool->nretired);
    components = palloc_array(Datum, pool->nretired);
    anchors = palloc_array(Datum, pool->nretired);
    metadataKinds = palloc_array(Datum, pool->nretired);
    for (int start = 0; start < pool->nretired;)
    {
        const DliRetiredBlock *head = &pool->retired[start];
        int end = start + 1;
        BlockNumber limit = head->block + 1;

        while (end < pool->nretired && pool->retired[end].block == limit &&
               pool->retired[end].component == head->component &&
               !head->anchor && !pool->retired[end].anchor &&
               pool->retired[end].metadataKind == head->metadataKind)
        {
            end++;
            limit++;
        }
        if (end < pool->nretired && pool->retired[end].block < limit)
            elog(ERROR, "duplicate temporal DLI retirement block");
        firsts[groups] = Int64GetDatum(head->block);
        ends[groups] = Int64GetDatum(limit);
        components[groups] = Int64GetDatum(head->component);
        anchors[groups] = BoolGetDatum(head->anchor);
        metadataKinds[groups++] = Int64GetDatum(head->metadataKind);
        start = end;
    }
    get_typlenbyvalalign(INT8OID, &elemLength, &elemByVal, &elemAlign);
    values[3] = PointerGetDatum(construct_array(firsts, groups, INT8OID, elemLength, elemByVal, elemAlign));
    values[4] = PointerGetDatum(construct_array(ends, groups, INT8OID, elemLength, elemByVal, elemAlign));
    values[5] = PointerGetDatum(construct_array(components, groups, INT8OID, elemLength, elemByVal, elemAlign));
    if (pool->metadataGrants)
        values[7] = PointerGetDatum(construct_array(metadataKinds, groups, INT8OID,
                                                     elemLength, elemByVal, elemAlign));
    if (pool->typedGrants)
    {
        get_typlenbyvalalign(BOOLOID, &elemLength, &elemByVal, &elemAlign);
        values[6] = PointerGetDatum(construct_array(anchors, groups, BOOLOID,
                                                     elemLength, elemByVal, elemAlign));
    }
    if (SPI_connect() != SPI_OK_CONNECT ||
        SPI_execute_with_args(
            pool->metadataGrants ?
            "INSERT INTO dli_research.temporal_posting_pool SELECT $1,$2,r.first,r.finish,r.component,$3,"
            "pg_current_xact_id(),r.anchor,r.kind FROM unnest($4,$5,$6,$7,$8) AS r(first,finish,component,anchor,kind) "
            "WHERE NOT COALESCE((SELECT p.end_block>r.first "
            "FROM dli_research.temporal_posting_pool p WHERE p.index_oid=$1 AND p.physical_file=$2 "
            "AND p.first_block<r.finish ORDER BY p.first_block DESC LIMIT 1),false)" :
            pool->typedGrants ?
            "INSERT INTO dli_research.temporal_posting_pool SELECT $1,$2,r.first,r.finish,r.component,$3,"
            "pg_current_xact_id(),r.anchor FROM unnest($4,$5,$6,$7) AS r(first,finish,component,anchor) "
            "WHERE NOT COALESCE((SELECT p.end_block>r.first "
            "FROM dli_research.temporal_posting_pool p WHERE p.index_oid=$1 AND p.physical_file=$2 "
            "AND p.first_block<r.finish ORDER BY p.first_block DESC LIMIT 1),false)" :
            "INSERT INTO dli_research.temporal_posting_pool SELECT $1,$2,r.first,r.finish,r.component,$3,"
            "pg_current_xact_id() FROM unnest($4,$5,$6) AS r(first,finish,component) "
            "WHERE NOT COALESCE((SELECT p.end_block>r.first "
            "FROM dli_research.temporal_posting_pool p WHERE p.index_oid=$1 AND p.physical_file=$2 "
            "AND p.first_block<r.finish ORDER BY p.first_block DESC LIMIT 1),false)",
            pool->metadataGrants ? 8 : pool->typedGrants ? 7 : 6, types, values, NULL, false, 0) != SPI_OK_INSERT || SPI_processed != groups ||
        SPI_finish() != SPI_OK_FINISH)
        elog(ERROR, "could not record temporal DLI retired pages");
}

void
DliCensusPostingPool(Relation index, int64 generation, DliBlockVisitor eligible,
                     DliBlockVisitor pending, void *context)
{
    Oid types[] = {OIDOID, OIDOID};
    Datum values[] = {ObjectIdGetDatum(RelationGetRelid(index)), ObjectIdGetDatum(index->rd_locator.relNumber)};
    BlockNumber blocks = RelationGetNumberOfBlocks(index);
    int64 previousEnd = 0;

    if (SPI_connect() != SPI_OK_CONNECT ||
        SPI_execute_with_args(
            "SELECT first_block,end_block,retired_generation,"
            "retired_xid IS NOT DISTINCT FROM pg_current_xact_id_if_assigned() "
            "FROM dli_research.temporal_posting_pool WHERE " POOL_KEY " ORDER BY first_block",
            2, types, values, NULL, false, 0) != SPI_OK_SELECT)
        elog(ERROR, "could not audit temporal DLI posting pool");
    for (uint64 i = 0; i < SPI_processed; i++)
    {
        HeapTuple tuple = SPI_tuptable->vals[i];
        TupleDesc desc = SPI_tuptable->tupdesc;
        int64 first = RequiredBigint(tuple, desc, 1);
        int64 end = RequiredBigint(tuple, desc, 2);
        int64 retiredGeneration = RequiredBigint(tuple, desc, 3);
        bool isnull;
        bool isPending = DatumGetBool(SPI_getbinval(tuple, desc, 4, &isnull));

        if (isnull || first <= 0 || first < previousEnd || end <= first || end > blocks ||
            retiredGeneration < 2 || retiredGeneration > generation)
            elog(ERROR, "inconsistent temporal DLI posting pool census");
        previousEnd = end;
        for (int64 block = first; block < end; block++)
        {
            CHECK_FOR_INTERRUPTS();
            (isPending ? pending : eligible)((BlockNumber) block, context);
        }
    }
    if (SPI_finish() != SPI_OK_FINISH)
        elog(ERROR, "could not close temporal DLI posting pool census");
}
