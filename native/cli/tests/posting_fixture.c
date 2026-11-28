/* Linked only into the local test build. Operates on disposable empty indexes. */
#include "postgres.h"

#include "access/genam.h"
#include "access/generic_xlog.h"
#include "storage/bufmgr.h"
#include "fmgr.h"
#include "utils/builtins.h"
#include "utils/rel.h"

#include "cli_postings.h"

static void
SumTid(ItemPointer tid, void *context)
{
    uint64 *sum = context;

    *sum += ItemPointerGetBlockNumber(tid);
}

static bool
EvenTid(ItemPointer tid, void *context)
{
    return ItemPointerGetBlockNumber(tid) % 2 == 0;
}

PG_FUNCTION_INFO_V1(cli_posting_fixture);
Datum
cli_posting_fixture(PG_FUNCTION_ARGS)
{
    Oid relation = PG_GETARG_OID(0);
    char *op = text_to_cstring(PG_GETARG_TEXT_PP(1));
    CliPostingChain chain = {
        .bucket = (uint64) PG_GETARG_INT64(2),
        .anchor = (BlockNumber) PG_GETARG_INT64(3)
    };
    int from = PG_GETARG_INT32(4);
    int to = PG_GETARG_INT32(5);
    bool inspect = strcmp(op, "check") == 0;
    Relation index = index_open(relation, inspect ? AccessShareLock : RowExclusiveLock);

    if (strcmp(op, "create") == 0)
        chain = CliCreatePostingChain(index, chain.bucket);
    else if (strcmp(op, "append") == 0)
    {
        for (int i = from; i <= to; i++)
        {
            ItemPointerData tid;

            ItemPointerSet(&tid, i, FirstOffsetNumber);
            CliAppendPosting(index, chain, &tid);
        }
    }
    else if (strcmp(op, "prune") == 0)
        CliPrunePostings(index, chain, EvenTid, NULL);
    else if (strcmp(op, "damage") == 0)
    {
        Buffer buffer = ReadBuffer(index, to);
        GenericXLogState *wal;
        Page page;

        LockBuffer(buffer, BUFFER_LOCK_EXCLUSIVE);
        wal = GenericXLogStart(index);
        page = GenericXLogRegisterBuffer(wal, buffer, 0);
        /* Preserve the page layout but invalidate its stored checksum. For
         * the selected freshly extended page the last used byte is a TID. */
        page[((PageHeader) page)->pd_lower - 1] ^= 1;
        GenericXLogFinish(wal);
        UnlockReleaseBuffer(buffer);
    }
    else if (!inspect)
        elog(ERROR, "unknown CLI posting fixture operation");

    if (inspect)
    {
        uint64 sum = 0;
        CliPostingCounts counts = CliVisitPostings(index, chain, SumTid, &sum);

        index_close(index, AccessShareLock);
        PG_RETURN_TEXT_P(cstring_to_text(psprintf(UINT64_FORMAT ":" UINT64_FORMAT ":" UINT64_FORMAT,
                                                 counts.slots, counts.tombstones, sum)));
    }
    index_close(index, RowExclusiveLock);
    PG_RETURN_TEXT_P(cstring_to_text(psprintf("%u", chain.anchor)));
}
