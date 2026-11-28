/* Linked only into the local test build. Operates on disposable empty indexes. */
#include "postgres.h"

#include "access/genam.h"
#include "access/generic_xlog.h"
#include "storage/bufmgr.h"
#include "fmgr.h"
#include "utils/builtins.h"
#include "utils/rel.h"

#include "ivfflat.h"
#include "lmi_router.h"
#include "cli_am.h"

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

static void
DigestTid(ItemPointer tid, void *context)
{
    StringInfo stream = context;

    appendStringInfo(stream, "%u/%u;", ItemPointerGetBlockNumber(tid),
                     ItemPointerGetOffsetNumber(tid));
}

PG_FUNCTION_INFO_V1(cli_fixture_generation);
Datum
cli_fixture_generation(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), AccessShareLock);
    CliLoadedGeneration loaded = CliReadCurrent(index);
    StringInfoData output;

    initStringInfo(&output);
    appendStringInfo(&output, "generation=" INT64_FORMAT " dimensions=%d buckets=%d next=" INT64_FORMAT
                     " last=%d capacity=%d mode=%d entropy=%.17g\nmodel=",
                     loaded.state.generation, loaded.state.dimensions, loaded.state.buckets,
                     loaded.state.nextBucket, loaded.state.bucketsLast, loaded.state.bucketMax,
                     loaded.state.imbalance, loaded.state.initialEntropy);
    for (Size i = 0; i < loaded.model->bytes; i++)
        appendStringInfo(&output, "%02x", loaded.model->raw[i]);
    appendStringInfoChar(&output, '\n');
    for (int i = 0; i < loaded.state.buckets; i++)
    {
        CliPostingChain chain = loaded.chains[i];
        StringInfoData stream;
        CliPostingCounts counts;
        unsigned char hash[PG_SHA256_DIGEST_LENGTH];
        pg_cryptohash_ctx *sha = pg_cryptohash_create(PG_SHA256);

        initStringInfo(&stream);
        counts = CliVisitPostings(index, chain, DigestTid, &stream);
        appendStringInfo(&stream, "/" UINT64_FORMAT "/" UINT64_FORMAT, counts.slots, counts.tombstones);
        if (pg_cryptohash_init(sha) || pg_cryptohash_update(sha, (unsigned char *) stream.data, stream.len) ||
            pg_cryptohash_final(sha, hash, sizeof(hash)))
            elog(ERROR, "cannot hash fixture posting chain");
        pg_cryptohash_free(sha);
        appendStringInfo(&output, "row=%d bucket=" UINT64_FORMAT " anchor=%u postings=", i, chain.bucket, chain.anchor);
        for (int j = 0; j < sizeof(hash); j++)
            appendStringInfo(&output, "%02x", hash[j]);
        appendStringInfoChar(&output, '\n');
        pfree(stream.data);
    }
    index_close(index, AccessShareLock);
    PG_RETURN_TEXT_P(cstring_to_text(output.data));
}
