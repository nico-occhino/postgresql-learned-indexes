/* Validate an external training plan and publish it with one selector update. */
#include "postgres.h"

#include "access/genam.h"
#include "access/table.h"
#include "access/tableam.h"
#include "access/xact.h"
#include "catalog/index.h"
#include "catalog/pg_class_d.h"
#include "commands/defrem.h"
#include "executor/tuptable.h"
#include "fmgr.h"
#include "funcapi.h"
#include "miscadmin.h"
#include "port/pg_bswap.h"
#include "storage/lmgr.h"
#include "utils/acl.h"
#include "utils/array.h"
#include "utils/builtins.h"
#include "utils/hsearch.h"
#include "utils/lsyscache.h"
#include "utils/jsonb.h"
#include "utils/rel.h"
#include "utils/snapmgr.h"
#include "utils/tuplestore.h"

#include "ivfflat.h"
#include "lmi_router.h"
#include "cli_am.h"

typedef struct CliMember
{
    uint64 key;                    /* Visible heap TID, also the hash key. */
    ItemPointerData root;          /* Root TID used by ordinary index fetch. */
    int oldBucket;
    int destination;
} CliMember;

typedef struct CliCensus
{
    HTAB *members;
    IndexFetchTableData *fetch;
    TupleTableSlot *slot;
    Snapshot snapshot;
    int bucket;
    bool invisible;
} CliCensus;

typedef struct CliMaintenance
{
    Relation heap;
    Relation index;
    AttrNumber attr;
    Snapshot snapshot;
    CliLoadedGeneration loaded;
    CliCensus census;
} CliMaintenance;

static uint64
Key(ItemPointer tid)
{
    return ((uint64) ItemPointerGetBlockNumber(tid) << 16) | ItemPointerGetOffsetNumber(tid);
}

static void
RecordMember(ItemPointer tid, void *opaque)
{
    CliCensus *census = opaque;
    ItemPointerData visible = *tid;
    CliMember *member;
    bool again = false;
    bool dead = false;
    bool duplicate;
    uint64 key;

    ExecClearTuple(census->slot);
    if (!table_index_fetch_tuple(census->fetch, &visible, census->snapshot,
                                 census->slot, &again, &dead))
    {
        /* Even a currently dead or rolled-back TID must be removed by the
         * ordinary VACUUM callback before maintenance can abandon it. */
        census->invisible = true;
        return;
    }
    key = Key(&census->slot->tts_tid);
    member = hash_search(census->members, &key, HASH_ENTER, &duplicate);
    if (duplicate)
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("duplicate CLI maintenance member")));
    member->root = *tid;
    member->oldBucket = census->bucket;
}

static CliMaintenance
Open(Oid indexOid, bool publish)
{
    CliMaintenance state = {0};
    Oid heapOid = IndexGetRelation(indexOid, false);
    HASHCTL hash = {.keysize = sizeof(uint64), .entrysize = sizeof(CliMember)};

    if (XactIsoLevel != XACT_READ_COMMITTED || IsSubTransaction())
        ereport(ERROR, (errcode(ERRCODE_FEATURE_NOT_SUPPORTED),
                        errmsg("CLI maintenance requires top-level READ COMMITTED")));
    if (!object_ownercheck(RelationRelationId, indexOid, GetUserId()))
        aclcheck_error(ACLCHECK_NOT_OWNER, OBJECT_INDEX, get_rel_name(indexOid));

    /* Preserve DML's heap-before-index relation lock order. Take the
     * snapshot after both locks so even a blocked statement sees the
     * writer that just committed. The locks stay through transaction end. */
    state.heap = table_open(heapOid, ShareLock);
    state.index = index_open(indexOid, publish ? AccessExclusiveLock : AccessShareLock);
    if (state.index->rd_rel->relam != get_index_am_oid("cli", false) ||
        state.index->rd_index->indrelid != heapOid || !state.index->rd_index->indisvalid)
        ereport(ERROR, (errcode(ERRCODE_WRONG_OBJECT_TYPE), errmsg("expected a valid CLI index")));
    state.attr = state.index->rd_index->indkey.values[0];
    state.snapshot = RegisterSnapshot(GetLatestSnapshot());
    state.loaded = CliReadCurrent(state.index);
    state.census.members = hash_create("CLI maintenance membership", 128, &hash, HASH_ELEM | HASH_BLOBS);
    state.census.snapshot = state.snapshot;
    state.census.fetch = table_index_fetch_begin(state.heap);
    state.census.slot = table_slot_create(state.heap, NULL);
    for (int i = 0; i < state.loaded.state.buckets; i++)
    {
        state.census.bucket = i;
        CliVisitPostings(state.index, state.loaded.chains[i], RecordMember, &state.census);
    }
    ExecDropSingleTupleTableSlot(state.census.slot);
    table_index_fetch_end(state.census.fetch);
    return state;
}

static void
Close(CliMaintenance *state)
{
    UnregisterSnapshot(state->snapshot);
    index_close(state->index, NoLock);
    table_close(state->heap, NoLock);
}

static void
DigestBytes(pg_cryptohash_ctx *sha, const void *value, Size bytes)
{
    if (pg_cryptohash_update(sha, value, bytes))
        elog(ERROR, "could not hash CLI maintenance input");
}

static void
HashNumber(pg_cryptohash_ctx *sha, uint64 n)
{
    n = pg_hton64(n);
    DigestBytes(sha, &n, sizeof(n));
}

static char *
PreparationDigest(CliMaintenance *state)
{
    int64 population;
    char *heap = CliHeapDigest(state->heap, state->attr, state->snapshot, &population);
    pg_cryptohash_ctx *sha = pg_cryptohash_create(PG_SHA256);
    unsigned char bytes[PG_SHA256_DIGEST_LENGTH];
    char *hex = palloc(2 * sizeof(bytes) + 1);
    TableScanDesc scan;
    TupleTableSlot *slot;

    if (population != hash_get_num_entries(state->census.members))
        ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("CLI membership count differs from heap")));
    if (pg_cryptohash_init(sha))
        elog(ERROR, "could not initialize CLI preparation digest");
    DigestBytes(sha, heap, strlen(heap));
    HashNumber(sha, state->index->rd_locator.relNumber);
    HashNumber(sha, state->loaded.state.generation);
    DigestBytes(sha, state->loaded.model->digest, sizeof(state->loaded.model->digest));
    for (int i = 0; i < state->loaded.state.buckets; i++)
    {
        HashNumber(sha, state->loaded.chains[i].bucket);
        HashNumber(sha, state->loaded.chains[i].anchor);
    }
    scan = table_beginscan_strat(state->heap, state->snapshot, 0, NULL, false, false);
    slot = table_slot_create(state->heap, NULL);
    while (table_scan_getnextslot(scan, ForwardScanDirection, slot))
    {
        uint64 key = Key(&slot->tts_tid);
        CliMember *member = hash_search(state->census.members, &key, HASH_FIND, NULL);

        if (member == NULL)
            ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("CLI membership omits a visible heap TID")));
        HashNumber(sha, key);
        HashNumber(sha, Key(&member->root));
        HashNumber(sha, state->loaded.chains[member->oldBucket].bucket);
    }
    ExecDropSingleTupleTableSlot(slot);
    table_endscan(scan);
    if (pg_cryptohash_final(sha, bytes, sizeof(bytes)))
        elog(ERROR, "could not finalize CLI preparation digest");
    pg_cryptohash_free(sha);
    for (int i = 0; i < sizeof(bytes); i++)
        snprintf(hex + 2 * i, 3, "%02x", bytes[i]);
    return hex;
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(cli_maintenance_prepare);
Datum
cli_maintenance_prepare(PG_FUNCTION_ARGS)
{
    CliMaintenance state = Open(PG_GETARG_OID(0), false);
    text *digest = cstring_to_text(PreparationDigest(&state));

    Close(&state);
    PG_RETURN_TEXT_P(digest);
}

static void
AppendExportHead(StringInfo json, CliMaintenance *state)
{
    const CliGeneration *g = &state->loaded.state;

    appendStringInfo(json, "{\"digest\":\"%s\",\"generation\":" INT64_FORMAT
                     ",\"bucket_max\":%d,\"buckets_last\":%d,\"next_bucket\":" INT64_FORMAT
                     ",\"initial_entropy\":%.17g,\"imbalance\":%s,\"invisible\":%s,\"model\":\"",
                     PreparationDigest(state), g->generation, g->bucketMax, g->bucketsLast, g->nextBucket,
                     g->initialEntropy, g->imbalance ? "true" : "false",
                     state->census.invisible ? "true" : "false");
    for (Size i = 0; i < state->loaded.model->bytes; i++)
        appendStringInfo(json, "%02x", state->loaded.model->raw[i]);
    appendStringInfoString(json, "\",\"bucket_ids\":[");
    for (int i = 0; i < g->buckets; i++)
        appendStringInfo(json, "%s" UINT64_FORMAT, i ? "," : "", state->loaded.chains[i].bucket);
    appendStringInfoChar(json, ']');
}

/* The caller joins these visible TIDs to stable point IDs while the same
 * transaction holds the preparation locks. Vector bytes stay in the heap. */
FUNCTION_PREFIX PG_FUNCTION_INFO_V1(cli_maintenance_export);
Datum
cli_maintenance_export(PG_FUNCTION_ARGS)
{
    CliMaintenance state = Open(PG_GETARG_OID(0), false);
    StringInfoData json;
    HASH_SEQ_STATUS walk;
    CliMember *member;
    bool first = true;

    initStringInfo(&json);
    AppendExportHead(&json, &state);
    appendStringInfoString(&json, ",\"members\":{");
    hash_seq_init(&walk, state.census.members);
    while ((member = hash_seq_search(&walk)) != NULL)
    {
        appendStringInfo(&json, "%s\"(" UINT64_FORMAT "," UINT64_FORMAT ")\":" UINT64_FORMAT,
                         first ? "" : ",", member->key >> 16, member->key & 65535,
                         state.loaded.chains[member->oldBucket].bucket);
        first = false;
    }
    appendStringInfoString(&json, "}}");
    Close(&state);
    return DirectFunctionCall1(jsonb_in, CStringGetDatum(json.data));
}

/* The same export without one large value. The first row is the state as
 * JSON text. Each later row holds packed big-endian members: heap block,
 * offset and bucket ID (4, 2 and 8 bytes). */
#define CLI_STREAM_MEMBERS 65536
#define CLI_STREAM_WIDTH 14

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(cli_maintenance_stream);
Datum
cli_maintenance_stream(PG_FUNCTION_ARGS)
{
    ReturnSetInfo *rsinfo = (ReturnSetInfo *) fcinfo->resultinfo;
    CliMaintenance state;
    StringInfoData json;
    HASH_SEQ_STATUS walk;
    CliMember *member;
    bytea *frame;
    char *out;
    int count = 0;
    Datum value;
    bool isnull = false;

    InitMaterializedSRF(fcinfo, MAT_SRF_USE_EXPECTED_DESC);
    state = Open(PG_GETARG_OID(0), false);
    initStringInfo(&json);
    AppendExportHead(&json, &state);
    appendStringInfo(&json, ",\"members\":%ld}", hash_get_num_entries(state.census.members));
    value = PointerGetDatum(cstring_to_text_with_len(json.data, json.len));
    tuplestore_putvalues(rsinfo->setResult, rsinfo->setDesc, &value, &isnull);
    pfree(json.data);

    frame = palloc(VARHDRSZ + CLI_STREAM_MEMBERS * CLI_STREAM_WIDTH);
    out = VARDATA(frame);
    hash_seq_init(&walk, state.census.members);
    for (;;)
    {
        member = hash_seq_search(&walk);
        if (count == CLI_STREAM_MEMBERS || (member == NULL && count > 0))
        {
            SET_VARSIZE(frame, VARHDRSZ + count * CLI_STREAM_WIDTH);
            value = PointerGetDatum(frame);
            tuplestore_putvalues(rsinfo->setResult, rsinfo->setDesc, &value, &isnull);
            count = 0;
        }
        if (member == NULL)
            break;
        uint32 block = pg_hton32((uint32) (member->key >> 16));
        uint16 offset = pg_hton16((uint16) (member->key & 65535));
        uint64 bucket = pg_hton64(state.loaded.chains[member->oldBucket].bucket);

        memcpy(out + count * CLI_STREAM_WIDTH, &block, 4);
        memcpy(out + count * CLI_STREAM_WIDTH + 4, &offset, 2);
        memcpy(out + count * CLI_STREAM_WIDTH + 6, &bucket, 8);
        count++;
    }
    Close(&state);
    return (Datum) 0;
}


static int
FindBucket(const CliPostingChain *chains, int count, uint64 key)
{
    int lo = 0;
    int hi = count;

    while (lo < hi)
    {
        int mid = lo + (hi - lo) / 2;

        if (chains[mid].bucket < key)
            lo = mid + 1;
        else
            hi = mid;
    }
    return lo < count && chains[lo].bucket == key ? lo : -1;
}

static Datum *
BucketIds(ArrayType *array, int *count)
{
    Datum *ids;
    int16 length;
    bool byValue;
    char alignment;

    if (ARR_NDIM(array) > 1 || ARR_HASNULL(array))
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                        errmsg("CLI bucket IDs require a one-dimensional array without nulls")));
    get_typlenbyvalalign(INT8OID, &length, &byValue, &alignment);
    deconstruct_array(array, INT8OID, length, byValue, alignment, &ids, NULL, count);
    return ids;
}

static CliPostingChain *
BuildDirectory(CliMaintenance *state, CliGeneration *next, ArrayType *ids)
{
    int count;
    Datum *items = BucketIds(ids, &count);
    CliPostingChain *chains;

    if (count < 1 || count > IVFFLAT_MAX_LISTS)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("invalid CLI output count")));
    next->buckets = count;
    chains = palloc0_array(CliPostingChain, count);
    for (int i = 0; i < count; i++)
    {
        int64 id = DatumGetInt64(items[i]);
        int old;

        if (id < 0 || (i > 0 && id <= (int64) chains[i - 1].bucket))
            ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                            errmsg("CLI output IDs must increase strictly")));
        chains[i].bucket = id;
        old = FindBucket(state->loaded.chains, state->loaded.state.buckets, id);
        if (old >= 0)
            chains[i].anchor = state->loaded.chains[old].anchor;
        else
        {
            if (id != next->nextBucket || id == PG_INT64_MAX)
                ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                                errmsg("new CLI bucket IDs must continue the allocation sequence")));
            next->nextBucket++;
        }
    }
    return chains;
}

static bool *
AffectedBuckets(CliLoadedGeneration *loaded, ArrayType *ids)
{
    int count;
    Datum *items = BucketIds(ids, &count);
    bool *affected = palloc0_array(bool, loaded->state.buckets);

    for (int i = 0; i < count; i++)
    {
        int64 id = DatumGetInt64(items[i]);
        int ordinal = id < 0 ? -1 : FindBucket(loaded->chains, loaded->state.buckets, id);

        if (ordinal < 0 || affected[ordinal])
            ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                            errmsg("affected CLI buckets must be unique currently allocated IDs")));
        affected[ordinal] = true;
    }
    return affected;
}

static int
AssignMoved(CliMaintenance *state, TupleTableSlot *slot, LmiModel *model)
{
    bool isnull;
    Datum datum = slot_getattr(slot, state->attr, &isnull);
    HalfVector *value;
    Datum normalized;
    int newOrdinal;

    if (isnull)
        elog(ERROR, "null vector in validated CLI maintenance snapshot");
    value = DatumGetHalfVector(datum);
    normalized = IvfflatNormValue(IvfflatGetTypeInfo(state->index),
                                   state->index->rd_indcollation[0], PointerGetDatum(value));
    newOrdinal = LmiAssign(model, normalized);
    if (DatumGetPointer(normalized) != (Pointer) value)
        pfree(DatumGetPointer(normalized));
    if ((Pointer) value != DatumGetPointer(datum))
        pfree(value);
    return newOrdinal;
}

static bool *
ReplaceMembership(CliMaintenance *state, CliPostingChain *chains, LmiModel *model,
                  bool *affected, bool dropEmpty)
{
    bool *replace = palloc0_array(bool, model->buckets);
    bool *nonempty = palloc0_array(bool, model->buckets);
    TableScanDesc scan = table_beginscan_strat(state->heap, state->snapshot, 0, NULL, false, false);
    TupleTableSlot *slot = table_slot_create(state->heap, NULL);
    HASH_SEQ_STATUS entries;
    CliMember *member;

    while (table_scan_getnextslot(scan, ForwardScanDirection, slot))
    {
        uint64 key = Key(&slot->tts_tid);
        int oldOutput;
        uint64 oldId;

        member = hash_search(state->census.members, &key, HASH_FIND, NULL);
        if (member == NULL)
            elog(ERROR, "CLI maintenance census changed inside a locked snapshot");
        oldId = state->loaded.chains[member->oldBucket].bucket;
        oldOutput = FindBucket(chains, model->buckets, oldId);
        member->destination = affected[member->oldBucket] ? AssignMoved(state, slot, model) : oldOutput;
        if (member->destination < 0)
            ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                            errmsg("cannot remove a CLI bucket containing untouched live rows")));
        nonempty[member->destination] = true;
        if (member->destination != oldOutput)
        {
            if (oldOutput >= 0)
                replace[oldOutput] = true;
            replace[member->destination] = true;
        }
    }
    ExecDropSingleTupleTableSlot(slot);
    table_endscan(scan);

    for (int i = 0; i < model->buckets; i++)
        if ((!dropEmpty || nonempty[i]) &&
            (!BlockNumberIsValid(chains[i].anchor) || chains[i].anchor == 0 || replace[i]))
        {
            chains[i] = CliCreatePostingChain(state->index, chains[i].bucket);
            replace[i] = true;
        }

    hash_seq_init(&entries, state->census.members);
    while ((member = hash_seq_search(&entries)) != NULL)
        if (replace[member->destination])
            CliAppendPosting(state->index, chains[member->destination], &member->root);
    return nonempty;
}

/* Shrink only after actual native argmax and reassignment. An untouched
 * stable bucket ID retains its relative position. Keep the allocation
 * high-water mark even when a just-created output is already empty. */
static unsigned char *
DropEmptyOutputs(CliGeneration *next, CliPostingChain *chains, LmiModel *model,
                 const bool *nonempty, Size *bytes)
{
    Size prefix = 16 + (Size) model->hidden * (model->dims + 1) * 4;
    Size rowBytes = (model->hidden ? model->hidden : model->dims) * 4;
    Size biasBytes = model->hidden ? 4 : 0;
    const unsigned char *weights = model->raw + prefix;
    const unsigned char *bias = weights + model->buckets * rowBytes;
    unsigned char *raw;
    uint32 survivors = 0;
    int dest = 0;

    for (int i = 0; i < model->buckets; i++)
        survivors += nonempty[i];
    if (!survivors)
        elog(ERROR, "CLI cannot drop every output of a nonempty index");
    if (survivors == model->buckets)
        return model->raw;
    *bytes = prefix + survivors * (rowBytes + biasBytes);
    raw = palloc(*bytes);
    memcpy(raw, model->raw, prefix);
    for (int i = 0; i < 4; i++)
        raw[12 + i] = (survivors >> (8 * i)) & 255;
    for (int i = 0; i < model->buckets; i++)
        if (nonempty[i])
        {
            memcpy(raw + prefix + dest * rowBytes, weights + i * rowBytes, rowBytes);
            if (biasBytes)
                memcpy(raw + prefix + survivors * rowBytes + dest * 4, bias + i * 4, 4);
            chains[dest++] = chains[i];
        }
    next->buckets = survivors;
    return raw;
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(cli_maintenance_publish);
Datum
cli_maintenance_publish(PG_FUNCTION_ARGS)
{
    CliMaintenance state = Open(PG_GETARG_OID(0), true);
    char *wanted = text_to_cstring(PG_GETARG_TEXT_PP(1));
    bytea *payload;
    CliGeneration next;
    CliPostingChain *chains;
    bool *affected;
    LmiModel *model;
    BlockNumber root;
    const char *status;
    bool dropEmpty = PG_NARGS() == 7 && PG_GETARG_BOOL(6);

    if (strcmp(wanted, PreparationDigest(&state)) != 0)
        status = "stale";
    else if (state.census.invisible)
        status = "deferred_invisible";
    else if (hash_get_num_entries(state.census.members) == 0)
        status = "idle_empty";
    else
    {
        next = state.loaded.state;
        if (next.generation == PG_INT64_MAX)
            elog(ERROR, "CLI generation counter exhausted");
        next.generation++;
        chains = BuildDirectory(&state, &next, PG_GETARG_ARRAYTYPE_P(3));
        affected = AffectedBuckets(&state.loaded, PG_GETARG_ARRAYTYPE_P(4));
        Size bytes;
        unsigned char *raw;
        bool *nonempty;

        payload = PG_GETARG_BYTEA_PP(2);
        model = CliDecodeModel((unsigned char *) VARDATA_ANY(payload), VARSIZE_ANY_EXHDR(payload),
                          next.dimensions, next.buckets);
        if ((model->hidden == 0) != (state.loaded.model->hidden == 0))
            ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("cannot change CLI routing kind")));
        model->half_input = true;
        nonempty = ReplaceMembership(&state, chains, model, affected, dropEmpty);
        bytes = model->bytes;
        raw = dropEmpty ? DropEmptyOutputs(&next, chains, model, nonempty, &bytes) : model->raw;
        if (PG_GETARG_BOOL(5))
            next.bucketsLast = next.buckets;
        root = CliStoreGeneration(state.index, &next, chains, raw, bytes);
        CliSwitchSelector(state.index, next.generation, root);
        /* A caller cannot later disable this commit's local durability. */
        ForceSyncCommit();
        status = "published";
    }
    Close(&state);
    PG_RETURN_TEXT_P(cstring_to_text(status));
}
