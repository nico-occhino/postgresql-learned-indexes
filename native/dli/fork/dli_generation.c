/*
 * A private generation stamp and a transactional selector. The SQL bindings
 * are scratch-cluster fixtures. The v5 scan and insert paths never read them.
 */
#include "postgres.h"

#include "access/genam.h"
#include "access/generic_xlog.h"
#include "access/table.h"
#include "access/tableam.h"
#include "catalog/pg_type_d.h"
#include "executor/tuptable.h"
#include "fmgr.h"
#include "port/pg_crc32c.h"
#include "utils/rel.h"
#include "utils/snapmgr.h"

#include "ivfflat.h"
#include "lmi_router.h"
#include "dli_directory.h"

#define DLI_GENERATION_MAGIC 0x444c4947
#define DLI_GENERATION_VERSION 1

typedef struct DliGenerationStamp
{
    uint32 magic;
    uint32 format;
    Oid indexOid;
    RelFileLocator locator;
    BlockNumber block;
    int64 number;
    pg_crc32c crc;
} DliGenerationStamp;

static pg_crc32c
StampChecksum(const DliGenerationStamp *stamp)
{
    pg_crc32c crc;

    INIT_CRC32C(crc);
    COMP_CRC32C(crc, stamp, offsetof(DliGenerationStamp, crc));
    FIN_CRC32C(crc);
    return crc;
}

static BlockNumber
StageStamp(Relation index, int64 number)
{
    DliGenerationStamp stamp;
    Buffer buffer;
    Page page;
    GenericXLogState *wal;

    if (number <= 0 || !RelationNeedsWAL(index))
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                        errmsg("DLI generation requires a positive number and a logged index")));
    /* Relation extension allocates a private block. No active root is modified. */
    buffer = IvfflatNewBuffer(index, MAIN_FORKNUM);
    memset(&stamp, 0, sizeof(stamp));
    stamp.magic = DLI_GENERATION_MAGIC;
    stamp.format = DLI_GENERATION_VERSION;
    stamp.indexOid = RelationGetRelid(index);
    stamp.locator = index->rd_locator;
    stamp.block = BufferGetBlockNumber(buffer);
    stamp.number = number;
    stamp.crc = StampChecksum(&stamp);

    wal = GenericXLogStart(index);
    page = GenericXLogRegisterBuffer(wal, buffer, GENERIC_XLOG_FULL_IMAGE);
    PageInit(page, BLCKSZ, 0);
    memcpy(PageGetContents(page), &stamp, sizeof(stamp));
    /* Generic WAL preserves the ranges outside the page's free-space hole. */
    ((PageHeader) page)->pd_lower = MAXALIGN(SizeOfPageHeaderData) + sizeof(stamp);
    GenericXLogFinish(wal);
    UnlockReleaseBuffer(buffer);
    return stamp.block;
}

static void
CheckStamp(Relation index, int64 root, int64 generation)
{
    DliGenerationStamp stamp;
    Buffer buffer;
    Page page;
    PageHeader header;

    if (root <= 0 || root >= RelationGetNumberOfBlocks(index) || generation <= 0)
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED),
                        errmsg("DLI generation selector has an invalid root or number")));
    buffer = ReadBuffer(index, (BlockNumber) root);
    LockBuffer(buffer, BUFFER_LOCK_SHARE);
    page = BufferGetPage(buffer);
    header = (PageHeader) page;
    if (PageIsNew(page) || header->pd_lower != MAXALIGN(SizeOfPageHeaderData) + sizeof(stamp) ||
        header->pd_upper != BLCKSZ || header->pd_special != BLCKSZ)
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED),
                        errmsg("invalid DLI generation page bounds")));
    memcpy(&stamp, PageGetContents(page), sizeof(stamp));
    UnlockReleaseBuffer(buffer);

    if (stamp.magic != DLI_GENERATION_MAGIC || stamp.format != DLI_GENERATION_VERSION ||
        stamp.indexOid != RelationGetRelid(index) ||
        !RelFileLocatorEquals(stamp.locator, index->rd_locator) ||
        stamp.block != (BlockNumber) root || stamp.number != generation ||
        !EQ_CRC32C(stamp.crc, StampChecksum(&stamp)))
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED),
                        errmsg("DLI generation identity or checksum mismatch")));
}

static Datum
RequiredColumn(TupleTableSlot *slot, int column)
{
    bool isnull;
    Datum value = slot_getattr(slot, column, &isnull);

    if (isnull)
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED),
                        errmsg("DLI generation selector contains a null identity")));
    return value;
}

static void
ReadSelector(Relation index, Oid catalogOid, int64 *selectedGeneration, BlockNumber *selectedRoot)
{
    Relation catalog = table_open(catalogOid, AccessShareLock);
    TupleDesc desc = RelationGetDescr(catalog);
    TableScanDesc scan;
    TupleTableSlot *slot;
    int64 generation = 0;
    int64 root = 0;

    if (desc->natts != 3 || TupleDescAttr(desc, 0)->atttypid != OIDOID ||
        TupleDescAttr(desc, 1)->atttypid != INT8OID ||
        TupleDescAttr(desc, 2)->atttypid != INT8OID)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                        errmsg("invalid DLI generation selector table definition")));

    /*
     * The caller holds a shared index lock while a publisher holds the same
     * lock exclusively until transaction end. This prevents a SnapshotSelf
     * scan racing a commit and seeing zero or two versions of the selector.
     * Heap tuple visibility still belongs to the executor's query snapshot.
     */
    scan = table_beginscan(catalog, SnapshotSelf, 0, NULL);
    slot = table_slot_create(catalog, NULL);
    while (table_scan_getnextslot(scan, ForwardScanDirection, slot))
    {
        if (DatumGetObjectId(RequiredColumn(slot, 1)) == RelationGetRelid(index))
        {
            if (generation != 0)
                ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED),
                                errmsg("multiple visible DLI generation selectors")));
            generation = DatumGetInt64(RequiredColumn(slot, 2));
            root = DatumGetInt64(RequiredColumn(slot, 3));
            if (generation <= 0)
                ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED),
                                errmsg("invalid DLI generation number")));
        }
        ExecClearTuple(slot);
    }
    ExecDropSingleTupleTableSlot(slot);
    table_endscan(scan);
    table_close(catalog, AccessShareLock);

    if (generation <= 0 || root <= 0 || root >= InvalidBlockNumber)
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED),
                        errmsg("DLI generation selector has an invalid identity")));
    *selectedGeneration = generation;
    *selectedRoot = (BlockNumber) root;
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_test_stage_stamp);
Datum
dli_test_stage_stamp(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), AccessExclusiveLock);
    BlockNumber root;

    if (!DliIsIndex(index))
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("expected a DLI index")));
    root = StageStamp(index, PG_GETARG_INT64(1));
    /* Keep publication's index lock through the catalog update and commit. */
    index_close(index, NoLock);
    PG_RETURN_INT64(root);
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_test_current_stamp);
Datum
dli_test_current_stamp(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), AccessShareLock);
    int64 generation;
    BlockNumber root;

    if (!DliIsIndex(index))
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("expected a DLI index")));
    ReadSelector(index, PG_GETARG_OID(1), &generation, &root);
    CheckStamp(index, root, generation);
    index_close(index, AccessShareLock);
    PG_RETURN_INT64(generation);
}

/* Test-only check of a private or retired page independent of the selector. */
FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_test_validate_stamp);
Datum
dli_test_validate_stamp(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), AccessShareLock);

    if (!DliIsIndex(index))
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("expected a DLI index")));
    CheckStamp(index, PG_GETARG_INT64(1), PG_GETARG_INT64(2));
    index_close(index, AccessShareLock);
    PG_RETURN_VOID();
}

/* Resolve the transactional selector and verify the referenced real hierarchy
 * before exposing its identity to the scratch SQL driver. */
FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_test_selected_hierarchy);
Datum
dli_test_selected_hierarchy(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), AccessShareLock);
    int dimensions = PG_GETARG_INT32(2);
    int64 generation;
    BlockNumber root;
    int nlevels;
    DliBufferRoot buffer;
    DliLevelRoot *levels;

    if (!DliIsIndex(index))
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("expected a DLI index")));
    ReadSelector(index, PG_GETARG_OID(1), &generation, &root);
    levels = DliReadHierarchy(index, root, generation, dimensions, &nlevels, &buffer);
    pfree(levels);
    index_close(index, AccessShareLock);
    PG_RETURN_INT64(generation);
}
