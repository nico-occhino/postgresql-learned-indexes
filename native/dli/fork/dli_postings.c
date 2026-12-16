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
#include "dli_directory.h"
#include "dli_temporal_route.h"

#define DLI_POSTING_MAGIC 0x444c4950
#define DLI_POSTING_VERSION 2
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

/* VACUUM leaves the slot count and chain links stable. The all-zero TID is
 * reserved for a removed posting and is never a valid heap tuple pointer. */
static bool
RemovedPosting(const ItemPointerData *tid)
{
    static const ItemPointerData empty = {0};

    return memcmp(tid, &empty, sizeof(*tid)) == 0;
}

static void BadPosting(BlockNumber block);
static void ReadPostingPage(Relation index, Page page, BlockNumber block, const DliPostingKey *key,
                            int dimensions, Size width, DliPostingHeader *header);

#define DLI_BUFFER_MAGIC 0x444c4942

static void ReadBufferStateLocked(Relation index, Page page, BlockNumber root,
                                  int64 component, int dimensions);

static Buffer
PostingBuffer(Relation index, DliRecycle *pool, BlockNumber next, int dimensions,
              Size width, int64 newComponent, bool *recycled)
{
    int64 retiredComponent = 0;
    int64 retiredGeneration = 0;
    bool anchorGrant = false;
    int metadataKind = 0;
    BlockNumber block = DliTakePostingPage(pool, &retiredComponent, &retiredGeneration,
                                           &anchorGrant, &metadataKind);
    DliPostingHeader old;
    DliPostingHeader checked;
    Buffer buffer;
    Page page;
    bool mutableImage;
    bool bufferGrant;
    static const uint8 noModel[PG_SHA256_DIGEST_LENGTH] = {0};

    *recycled = BlockNumberIsValid(block);
    if (!*recycled)
        return IvfflatNewBuffer(index, MAIN_FORKNUM);
    if (BlockNumberIsValid(next) && block <= next)
        elog(ERROR, "recycled temporal DLI chain must descend");
    buffer = ReadBuffer(index, block);
    LockBuffer(buffer, BUFFER_LOCK_EXCLUSIVE);
    page = BufferGetPage(buffer);
    /* The free-space grant survives an aborted physical overwrite. A high
     * component may be that private image. All active components are still
     * forbidden. A drained-buffer grant encodes the old low odd component,
     * which names the generation that created the buffer. That generation
     * precedes the retiring one, and is older than its predecessor when a
     * vacuum publication kept the buffer. Component 1 is always protected. */
    bufferGrant = retiredGeneration >= 3 && retiredComponent > 1 &&
        retiredComponent < DLI_RECYCLE_COMPONENT_MIN && (retiredComponent & 1) != 0 &&
        retiredComponent / 2 <= retiredGeneration - 1;
    if (anchorGrant)
    {
        uint32 magic;

        if (!bufferGrant || retiredComponent == pool->activeBuffer)
            elog(ERROR, "invalid temporal DLI buffer anchor grant");
        memcpy(&magic, PageGetContents(page), sizeof(magic));
        if (magic == DLI_BUFFER_MAGIC)
        {
            ReadBufferStateLocked(index, page, block, retiredComponent, dimensions);
            pool->anchorUsed++;
            return buffer;
        }
    }
    if (metadataKind != 0)
    {
        if (metadataKind == DLI_HIERARCHY &&
            (retiredComponent <= 1 || retiredComponent != retiredGeneration - 1))
            elog(ERROR, "invalid retired temporal DLI hierarchy grant");
        for (int i = 0; i < pool->nactive; i++)
            if ((metadataKind == DLI_LEVEL_DIRECTORY && retiredComponent == pool->active[i].component) ||
                (metadataKind == DLI_LEVEL_MODEL && retiredComponent == pool->active[i].modelComponent))
                elog(ERROR, "recycled temporal DLI metadata still has an active owner");
        if (DliReadRetiredMetadataImage(index, page, block, metadataKind, retiredComponent, dimensions))
        {
            pool->metadataUsed++;
            return buffer;
        }
    }
    memcpy(&old, PageGetContents(page), sizeof(old));
    ReadPostingPage(index, page, block, &old.key, dimensions, width, &checked);
    mutableImage = memcmp(old.key.model, noModel, sizeof(noModel)) == 0;
    /* A typed anchor may contain a private sealed image after abort, but
     * cannot authorize rewriting an original mutable posting page. */
    if (((anchorGrant || metadataKind != 0) && (mutableImage || old.key.component < DLI_RECYCLE_COMPONENT_MIN)) ||
        old.key.component == 1 || old.key.component == pool->activeBuffer ||
        old.key.component == newComponent ||
        (old.key.component != retiredComponent && old.key.component < DLI_RECYCLE_COMPONENT_MIN) ||
        (mutableImage && (!bufferGrant || old.key.component != retiredComponent || old.key.bucket != 0)))
        elog(ERROR, "recycled temporal DLI page has an unexpected physical owner");
    for (int i = 0; i < pool->nactive; i++)
        if (old.key.component == pool->active[i].component)
            elog(ERROR, "recycled temporal DLI page is still active");
    if (metadataKind != 0)
        pool->metadataUsed++;
    else if (anchorGrant)
        pool->anchorUsed++;
    else if (bufferGrant)
        pool->bufferUsed++;
    return buffer;
}

int64
DliPostingPagesNeeded(int dimensions, int64 count)
{
    int capacity = (BLCKSZ - DLI_PAYLOAD_START - sizeof(DliPostingHeader)) / PostingWidth(dimensions);

    if (capacity <= 0 || count < 0)
        elog(ERROR, "invalid temporal DLI posting page geometry");
    return count / capacity + (count % capacity != 0);
}

BlockNumber
DliSealPostingsRecycled(Relation index, const DliPostingKey *key, int dimensions,
                        const DliPostingInput *input, int count, DliRecycle *pool)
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
        bool recycled;
#ifdef DLI_RECLAIM_TEST_FAULTS
        int64 bufferUsedBefore = pool != NULL ? pool->bufferUsed : 0;
        int64 anchorUsedBefore = pool != NULL ? pool->anchorUsed : 0;
        int64 metadataUsedBefore = pool != NULL ? pool->metadataUsed : 0;
#endif

        CHECK_FOR_INTERRUPTS();
        buffer = PostingBuffer(index, pool, next, dimensions, width, key->component, &recycled);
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
        if (recycled && pool->used == 1)
            DliRecycleFault("page_image");
        GenericXLogFinish(wal);
        UnlockReleaseBuffer(buffer);
        if (recycled && pool->used == 1)
            DliRecycleFault("page_wal");
#ifdef DLI_RECLAIM_TEST_FAULTS
        if (bufferUsedBefore == 0 && pool != NULL && pool->bufferUsed == 1)
            DliRecycleFault("drained_buffer_page_wal");
        if (anchorUsedBefore == 0 && pool != NULL && pool->anchorUsed == 1)
            DliRecycleFault("drained_buffer_anchor_wal");
        if (metadataUsedBefore == 0 && pool != NULL && pool->metadataUsed == 1)
            DliRecycleFault("retired_metadata_page_wal");
        /* Crash with a WAL-logged tail, before the rest of this new chain. */
        if (pool == NULL && end == count && begin > 0)
            DliRecycleFault("append_chain_tail_wal");
#endif
        next = header.self;
        end = begin;
    }
    return next;
}

BlockNumber
DliSealPostings(Relation index, const DliPostingKey *key, int dimensions,
                const DliPostingInput *input, int count)
{
    return DliSealPostingsRecycled(index, key, dimensions, input, count, NULL);
}

static void
BadPosting(BlockNumber block)
{
    ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED),
                    errmsg("invalid DLI posting page at block %u", block)));
}

static void
ReadPostingPage(Relation index, Page page, BlockNumber block, const DliPostingKey *key,
                int dimensions, Size width, DliPostingHeader *header)
{
    PageHeader bounds = (PageHeader) page;
    Size bytes;
    const char *payload;

    if (PageIsNew(page) || bounds->pd_lower < DLI_PAYLOAD_START + sizeof(*header) ||
        bounds->pd_lower > BLCKSZ || bounds->pd_upper != BLCKSZ ||
        bounds->pd_special != BLCKSZ)
        BadPosting(block);
    memcpy(header, PageGetContents(page), sizeof(*header));
    bytes = header->entries * width;
    payload = (const char *) PageGetContents(page) + sizeof(*header);
    if (header->magic != DLI_POSTING_MAGIC || header->version != DLI_POSTING_VERSION ||
        header->owner != RelationGetRelid(index) ||
        !RelFileLocatorEquals(header->locator, index->rd_locator) ||
        header->self != block || header->dimensions != dimensions || header->entries == 0 ||
        (BlockNumberIsValid(header->next) && (header->next == 0 || header->next >= block)) ||
        !MatchesKey(&header->key, key) ||
        DLI_PAYLOAD_START + sizeof(*header) + bytes != bounds->pd_lower ||
        !EQ_CRC32C(header->crc, PostingChecksum(header, payload, bytes)))
        BadPosting(block);
}

static int64
VisitPostings(Relation index, const DliPostingKey *key, BlockNumber first,
              int dimensions, DliPostingVisitor visit, DliBlockVisitor visitBlock, void *context)
{
    Size width = PostingWidth(dimensions);
    BlockNumber blocks = RelationGetNumberOfBlocks(index);
    BlockNumber block = first;
    HalfVector *value = visit != NULL ? InitHalfVector(dimensions) : NULL;
    char *copy = palloc(BLCKSZ);
    int64 count = 0;

    while (BlockNumberIsValid(block))
    {
        Buffer buffer;
        Page page;
        DliPostingHeader header;
        const char *payload;
        Size bytes;

        CHECK_FOR_INTERRUPTS();
        if (block == 0 || block >= blocks)
            BadPosting(block);
        buffer = ReadBuffer(index, block);
        LockBuffer(buffer, BUFFER_LOCK_SHARE);
        page = BufferGetPage(buffer);
        ReadPostingPage(index, page, block, key, dimensions, width, &header);
        bytes = header.entries * width;
        payload = (const char *) PageGetContents(page) + sizeof(header);
        memcpy(copy, payload, bytes);
        UnlockReleaseBuffer(buffer);
        if (visitBlock != NULL)
            visitBlock(block, context);

        for (int i = 0; i < header.entries; i++)
        {
            ItemPointerData tid;
            const char *item = copy + i * width;

            memcpy(&tid, item, sizeof(tid));
            if (RemovedPosting(&tid))
                continue;
            if (!ValidTid(&tid))
                BadPosting(block);
            if (visit != NULL)
            {
                memcpy(value->x, item + sizeof(tid), sizeof(half) * dimensions);
                visit(&tid, value, context);
            }
        }
        count += header.entries;
        block = header.next;
    }
    pfree(copy);
    if (value != NULL)
        pfree(value);
    return count;
}

int64
DliVisitPostings(Relation index, const DliPostingKey *key, BlockNumber first,
                 int dimensions, DliPostingVisitor visit, void *context)
{
    return VisitPostings(index, key, first, dimensions, visit, NULL, context);
}

int64
DliVisitPostingsCollectPages(Relation index, const DliPostingKey *key, BlockNumber first,
                             int dimensions, DliPostingVisitor visit, DliBlockVisitor visitBlock, void *context)
{
    return VisitPostings(index, key, first, dimensions, visit, visitBlock, context);
}

int64
DliVisitPostingPages(Relation index, const DliPostingKey *key, BlockNumber first,
                     int dimensions, DliBlockVisitor visit, void *context)
{
    return VisitPostings(index, key, first, dimensions, NULL, visit, context);
}

DliPostingPruneStats
DliPrunePostings(Relation index, const DliPostingKey *key, BlockNumber first,
                 int dimensions, const DliLevelRoot *trackedLevel,
                 IndexBulkDeleteCallback isDead, void *context)
{
    DliPostingPruneStats stats = {0};
    Size width = PostingWidth(dimensions);
    BlockNumber blocks = RelationGetNumberOfBlocks(index);
    BlockNumber block = first;

    while (BlockNumberIsValid(block))
    {
        Buffer buffer;
        Page page;
        DliPostingHeader header;
        const char *entries;
        GenericXLogState *wal = NULL;
        char *change = NULL;
        int removed = 0;

        CHECK_FOR_INTERRUPTS();
        if (block == 0 || block >= blocks)
            BadPosting(block);
        buffer = ReadBuffer(index, block);
        LockBuffer(buffer, BUFFER_LOCK_EXCLUSIVE);
        page = BufferGetPage(buffer);
        ReadPostingPage(index, page, block, key, dimensions, width, &header);
        entries = (const char *) PageGetContents(page) + sizeof(header);

        for (int i = 0; i < header.entries; i++)
        {
            ItemPointerData tid;

            memcpy(&tid, entries + i * width, sizeof(tid));
            if (RemovedPosting(&tid))
                continue;
            if (!ValidTid(&tid))
                BadPosting(block);
            if (!isDead(&tid, context))
            {
                stats.live++;
                continue;
            }
            if (wal == NULL)
            {
                wal = GenericXLogStart(index);
                page = GenericXLogRegisterBuffer(wal, buffer, 0);
                change = (char *) PageGetContents(page) + sizeof(header);
            }
            memset(change + i * width, 0, sizeof(tid));
            removed++;
        }
        if (wal != NULL)
        {
            Buffer directory = InvalidBuffer;

            stats.removed += removed;
            if (trackedLevel != NULL)
                directory = DliDecrementLevelPopulation(index, dimensions, trackedLevel, removed, wal);
            header.crc = PostingChecksum(&header, change, header.entries * width);
            memcpy(PageGetContents(page), &header, sizeof(header));
            GenericXLogFinish(wal);
            if (BufferIsValid(directory))
                UnlockReleaseBuffer(directory);
        }
        stats.slots += header.entries;
        block = header.next;
        UnlockReleaseBuffer(buffer);
    }
    return stats;
}

#define DLI_BUFFER_VERSION 1

typedef struct DliBufferState
{
    uint32 magic;
    uint32 version;
    Oid owner;
    RelFileLocator locator;
    BlockNumber self;
    BlockNumber head;
    int64 component;
    int64 entries;
    int32 dimensions;
    pg_crc32c crc;
} DliBufferState;

static pg_crc32c
BufferChecksum(const DliBufferState *state)
{
    pg_crc32c crc;

    INIT_CRC32C(crc);
    COMP_CRC32C(crc, state, offsetof(DliBufferState, crc));
    FIN_CRC32C(crc);
    return crc;
}

static void
WriteBufferState(Page page, DliBufferState *state)
{
    state->crc = BufferChecksum(state);
    memcpy(PageGetContents(page), state, sizeof(*state));
    ((PageHeader) page)->pd_lower = DLI_PAYLOAD_START + sizeof(*state);
}

static void ReadBufferState(Relation index, Page page, BlockNumber root, int64 component,
                            int dimensions, DliBufferState *state);

static Buffer
LockBufferState(Relation index, BlockNumber root, int64 component, int dimensions,
                int mode, DliBufferState *state)
{
    Buffer buffer;
    BlockNumber blocks = RelationGetNumberOfBlocks(index);

    if (root == 0 || root >= blocks)
        BadPosting(root);
    buffer = ReadBuffer(index, root);
    LockBuffer(buffer, mode);
    ReadBufferState(index, BufferGetPage(buffer), root, component, dimensions, state);
    return buffer;
}

static void
ReadBufferStateLocked(Relation index, Page page, BlockNumber root, int64 component, int dimensions)
{
    DliBufferState state;

    ReadBufferState(index, page, root, component, dimensions, &state);
}

static void
ReadBufferState(Relation index, Page page, BlockNumber root, int64 component, int dimensions,
                DliBufferState *state)
{
    PageHeader bounds = (PageHeader) page;

    if (PageIsNew(page) || bounds->pd_lower != DLI_PAYLOAD_START + sizeof(*state) ||
        bounds->pd_upper != BLCKSZ || bounds->pd_special != BLCKSZ)
        BadPosting(root);
    memcpy(state, PageGetContents(page), sizeof(*state));
    if (state->magic != DLI_BUFFER_MAGIC || state->version != DLI_BUFFER_VERSION ||
        state->owner != RelationGetRelid(index) ||
        !RelFileLocatorEquals(state->locator, index->rd_locator) ||
        state->self != root || state->component != component || state->dimensions != dimensions ||
        state->entries < 0 || (state->entries == 0) != !BlockNumberIsValid(state->head) ||
        (BlockNumberIsValid(state->head) && (state->head <= root || state->head >= RelationGetNumberOfBlocks(index))) ||
        !EQ_CRC32C(state->crc, BufferChecksum(state)))
        BadPosting(root);
}

BlockNumber
DliCreateMutableBuffer(Relation index, int64 component, int dimensions)
{
    Buffer buffer;
    GenericXLogState *wal;
    Page page;
    DliBufferState state = {0};

    (void) PostingWidth(dimensions);
    if (component <= 0 || !RelationNeedsWAL(index))
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("invalid DLI mutable buffer configuration")));
    buffer = IvfflatNewBuffer(index, MAIN_FORKNUM);
    state.magic = DLI_BUFFER_MAGIC;
    state.version = DLI_BUFFER_VERSION;
    state.owner = RelationGetRelid(index);
    state.locator = index->rd_locator;
    state.self = BufferGetBlockNumber(buffer);
    state.head = InvalidBlockNumber;
    state.component = component;
    state.dimensions = dimensions;
    wal = GenericXLogStart(index);
    page = GenericXLogRegisterBuffer(wal, buffer, GENERIC_XLOG_FULL_IMAGE);
    PageInit(page, BLCKSZ, 0);
    WriteBufferState(page, &state);
    GenericXLogFinish(wal);
    UnlockReleaseBuffer(buffer);
    return state.self;
}

void
DliAppendMutableBuffer(Relation index, BlockNumber root, int64 component, int dimensions,
                      const DliPostingInput *input)
{
    Size width = PostingWidth(dimensions);
    int capacity = (BLCKSZ - DLI_PAYLOAD_START - sizeof(DliPostingHeader)) / width;
    DliBufferState state;
    DliPostingHeader header = {0};
    DliPostingKey key = {0};
    Buffer anchor;
    Buffer head = InvalidBuffer;
    bool extend;
    GenericXLogState *wal;
    Page page;
    char *payload;
    char *item;

    if (component <= 0 || capacity < 1 || !RelationNeedsWAL(index) || !ValidTid(&input->tid) ||
        input->value->dim != dimensions || VARSIZE(input->value) != HALFVEC_SIZE(dimensions))
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("invalid DLI mutable posting")));
    key.component = component;
    anchor = LockBufferState(index, root, component, dimensions, BUFFER_LOCK_EXCLUSIVE, &state);
    if (state.entries == PG_INT64_MAX)
        ereport(ERROR, (errcode(ERRCODE_NUMERIC_VALUE_OUT_OF_RANGE), errmsg("DLI buffer population overflow")));
    if (BlockNumberIsValid(state.head))
    {
        head = ReadBuffer(index, state.head);
        LockBuffer(head, BUFFER_LOCK_EXCLUSIVE);
        ReadPostingPage(index, BufferGetPage(head), state.head, &key, dimensions, width, &header);
    }
    extend = !BufferIsValid(head) || header.entries == capacity;
    if (extend)
    {
        if (BufferIsValid(head))
            UnlockReleaseBuffer(head);
        head = IvfflatNewBuffer(index, MAIN_FORKNUM);
        memset(&header, 0, sizeof(header));
        header.magic = DLI_POSTING_MAGIC;
        header.version = DLI_POSTING_VERSION;
        header.owner = RelationGetRelid(index);
        header.locator = index->rd_locator;
        header.dimensions = dimensions;
        header.self = BufferGetBlockNumber(head);
        header.next = state.head;
        header.key.component = component;
        state.head = header.self;
    }

    /* Log the head mutation and anchor counter together. Readers hold the
     * same anchor lock while reading so the chain cannot change underneath. */
    wal = GenericXLogStart(index);
    page = GenericXLogRegisterBuffer(wal, head, extend ? GENERIC_XLOG_FULL_IMAGE : 0);
    if (extend)
        PageInit(page, BLCKSZ, 0);
    payload = (char *) PageGetContents(page) + sizeof(header);
    item = payload + header.entries * width;
    memcpy(item, &input->tid, sizeof(input->tid));
    memcpy(item + sizeof(input->tid), input->value->x, sizeof(half) * dimensions);
    header.entries++;
    header.crc = PostingChecksum(&header, payload, header.entries * width);
    memcpy(PageGetContents(page), &header, sizeof(header));
    ((PageHeader) page)->pd_lower = DLI_PAYLOAD_START + sizeof(header) + header.entries * width;
    state.entries++;
    WriteBufferState(GenericXLogRegisterBuffer(wal, anchor, 0), &state);
    GenericXLogFinish(wal);
    UnlockReleaseBuffer(head);
    UnlockReleaseBuffer(anchor);
}

static int64
VisitMutableBuffer(Relation index, BlockNumber root, int64 component, int dimensions,
                   DliPostingVisitor visit, DliBlockVisitor visitBlock, void *context)
{
    DliBufferState state;
    DliPostingKey key = {0};
    Buffer anchor;
    int64 count;

    anchor = LockBufferState(index, root, component, dimensions, BUFFER_LOCK_SHARE, &state);
    key.component = component;
    if (visitBlock != NULL)
        visitBlock(root, context);
    count = VisitPostings(index, &key, state.head, dimensions, visit, visitBlock, context);
    UnlockReleaseBuffer(anchor);
    if (count != state.entries)
        BadPosting(root);
    return count;
}

int64
DliVisitMutableBuffer(Relation index, BlockNumber root, int64 component, int dimensions,
                      DliPostingVisitor visit, void *context)
{
    return VisitMutableBuffer(index, root, component, dimensions, visit, NULL, context);
}

int64
DliVisitMutablePages(Relation index, BlockNumber root, int64 component, int dimensions,
                     DliBlockVisitor visit, void *context)
{
    return VisitMutableBuffer(index, root, component, dimensions, NULL, visit, context);
}

/* Retire only the sealed-off posting chain, never the mutable anchor.
 * The initial chain belongs to the protected generation-one fallback. */
void
DliRememberDrainedBuffer(Relation index, const DliBufferRoot *buffer,
                         int dimensions, int64 generation, DliRecycle *pool)
{
    DliBufferState state;
    DliPostingKey key = {0};
    Buffer anchor;
    int64 slots;

    if (generation == 1)
        return;
    /* A vacuum publication advances the generation and keeps the buffer. */
    if (buffer->component <= 1 || buffer->component >= DLI_RECYCLE_COMPONENT_MIN ||
        (buffer->component & 1) == 0 || buffer->component / 2 > generation)
        elog(ERROR, "inconsistent temporal DLI drained buffer generation");
    anchor = LockBufferState(index, buffer->root, buffer->component, dimensions,
                             BUFFER_LOCK_SHARE, &state);
    pool->sourceComponent = key.component = buffer->component;
    slots = DliVisitPostingPages(index, &key, state.head, dimensions,
                                 DliRememberRetiredPosting, pool);
    UnlockReleaseBuffer(anchor);
    if (slots != state.entries)
        BadPosting(buffer->root);
}

/* Planner estimate only. Read the anchor, never its posting chain. */
int64
DliMutablePostingSlots(Relation index, const DliBufferRoot *buffer, int dimensions)
{
    DliBufferState state;
    Buffer anchor;

    if (buffer->root == 0)
        return 0;
    anchor = LockBufferState(index, buffer->root, buffer->component, dimensions,
                             BUFFER_LOCK_SHARE, &state);
    UnlockReleaseBuffer(anchor);
    return state.entries;
}

DliPostingPruneStats
DliPruneMutableBuffer(Relation index, BlockNumber root, int64 component, int dimensions,
                      IndexBulkDeleteCallback isDead, void *context)
{
    DliBufferState state;
    DliPostingKey key = {0};
    Buffer anchor;
    DliPostingPruneStats stats;

    /* Follow append's lock order. The physical count remains valid because
     * pruning never changes page links or slot counts. */
    anchor = LockBufferState(index, root, component, dimensions, BUFFER_LOCK_EXCLUSIVE, &state);
    key.component = component;
    stats = DliPrunePostings(index, &key, state.head, dimensions, NULL, isDead, context);
    UnlockReleaseBuffer(anchor);
    if (stats.slots != state.entries)
        BadPosting(root);
    return stats;
}

extern Datum halfvec_cosine_distance(PG_FUNCTION_ARGS);
extern Datum halfvec_l2_squared_distance(PG_FUNCTION_ARGS);
extern Datum halfvec_negative_inner_product(PG_FUNCTION_ARGS);

/* Compare function identity, not the operator class name. Fail closed. */
DliMetric
DliIndexMetric(Relation index)
{
    PGFunction score = index_getprocinfo(index, 1, IVFFLAT_DISTANCE_PROC)->fn_addr;

    if (score == halfvec_cosine_distance)
        return DLI_METRIC_COSINE;
    if (score == halfvec_l2_squared_distance)
        return DLI_METRIC_L2;
    if (score == halfvec_negative_inner_product)
        return DLI_METRIC_IP;
    ereport(ERROR, (errcode(ERRCODE_FEATURE_NOT_SUPPORTED),
                    errmsg("temporal DLI supports halfvec cosine, L2 and inner product only")));
}

PGFunction
DliScoreFunction(DliMetric metric)
{
    if (metric == DLI_METRIC_L2)
        return halfvec_l2_squared_distance;
    if (metric == DLI_METRIC_IP)
        return halfvec_negative_inner_product;
    return halfvec_cosine_distance;
}

/* Cosine routers see normalized rows. L2 and IP routers see stored rows, so
 * that magnitudes are kept. The trainer applies the same rule. */
HalfVector *
DliRouteInput(DliMetric metric, HalfVector *value)
{
    if (metric != DLI_METRIC_COSINE)
        return value;
    return DatumGetHalfVector(DirectFunctionCall1(halfvec_l2_normalize, PointerGetDatum(value)));
}

/* Enumerate a candidate stream. PostgreSQL remains the authority for TID visibility. */
int64
DliVisitTemporalCandidates(Relation index, BlockNumber root, int64 generation, HalfVector *query,
                     int arity, int64 budget, bool density, bool exhaustive,
                     DliPostingVisitor visit, void *context, StringInfo selection)
{
    int nlevels;
    DliBufferRoot buffer;
    DliLevelRoot *levels = DliReadHierarchy(index, root, generation, query->dim, &nlevels, &buffer);
    const DliLevelRoot *byPosition[DLI_MAX_LEVELS] = {0};
    int startByPosition[DLI_MAX_LEVELS];
    int64 liveByLevel[DLI_MAX_LEVELS] = {0};
    bool proportional = dli_temporal_allocation == DLI_ALLOC_PROPORTIONAL;
    DliRouteBucket *input;
    DliBucketRoot *roots;
    DliRoutePlan plan;
    int totalBuckets = 0;
    int offset = 0;
    int64 visited = 0;
    HalfVector *routed = DliRouteInput(DliIndexMetric(index), query);
    Buffer anchor = InvalidBuffer;
    DliBufferState bufferState = {0};

    for (int i = 0; i < nlevels; i++)
        totalBuckets += levels[i].buckets;
    input = palloc_array(DliRouteBucket, totalBuckets);
    roots = palloc_array(DliBucketRoot, totalBuckets);
    for (int i = 0; i < nlevels; i++)
    {
        const DliLevelRoot *level = &levels[i];
        LmiModel *model = DliReadLevelModel(index, query->dim, level);
        DliBucketRoot *buckets = proportional ?
            DliReadTrackedLevelDirectory(index, query->dim, level, &liveByLevel[level->position]) :
            DliReadLevelDirectory(index, query->dim, level);
        float *logits = LmiPredict(model, PointerGetDatum(routed));

        if (proportional && liveByLevel[level->position] < 0)
            ereport(ERROR, (errcode(ERRCODE_OBJECT_NOT_IN_PREREQUISITE_STATE),
                            errmsg("DLI level has no tracked live population"),
                            errhint("Build the temporal index with track_live enabled.")));
        byPosition[level->position] = level;
        startByPosition[level->position] = offset;
        for (int b = 0; b < level->buckets; b++)
        {
            input[offset] = (DliRouteBucket) {level->position + 1, offset + 1, buckets[b].rows, logits[b]};
            roots[offset++] = buckets[b];
        }
        pfree(logits);
        pfree(buckets);
        pfree(model);
    }

    /* Lock after model inference. Hold the anchor only through selection and
     * optional buffer traversal, so its measured population stays consistent. */
    if (buffer.root != 0)
        anchor = LockBufferState(index, buffer.root, buffer.component, query->dim,
                                 BUFFER_LOCK_SHARE, &bufferState);
    if (selection != NULL && proportional)
    {
        StringInfoData trace;

        initStringInfo(&trace);
        appendStringInfo(&trace, "[" INT64_FORMAT ",[", bufferState.entries);
        for (int i = 0; i < totalBuckets; i++)
        {
            const DliRouteBucket *bucket = &input[i];
            int position = bucket->level - 1;

            appendStringInfo(&trace, "%s[%d,%d," INT64_FORMAT "," INT64_FORMAT ",%.17g]",
                             i == 0 ? "" : ",", bucket->level,
                             i - startByPosition[position], bucket->entries,
                             liveByLevel[position], bucket->score);
        }
        appendStringInfoString(&trace, "]]");
        elog(NOTICE, "Temporal DLI proportional inputs: %s", trace.data);
        pfree(trace.data);
    }
    plan = DliRouteSelect(input, totalBuckets, arity, bufferState.entries, budget, density, exhaustive,
                          proportional ? liveByLevel : NULL);
    if (selection != NULL)
    {
        /* Preserve the selector's purchase order. Level zero is the buffer. */
        for (int i = 0; i < plan.count; i++)
        {
            const DliRouteBucket *bucket = &plan.buckets[i];
            int ordinal = bucket->level == 0 ? 0 :
                bucket->ordinal - 1 - startByPosition[bucket->level - 1];

            appendStringInfo(selection, "%s[%d,%d," INT64_FORMAT "]",
                             i == 0 ? "" : ",", bucket->level, ordinal, bucket->entries);
        }
    }
    if (BufferIsValid(anchor))
    {
        for (int i = 0; i < plan.count; i++)
        {
            if (plan.buckets[i].level == 0)
            {
                DliPostingKey key = {0};

                key.component = buffer.component;
                visited = DliVisitPostings(index, &key, bufferState.head, query->dim, visit, context);
                if (visited != bufferState.entries)
                    BadPosting(buffer.root);
                break;
            }
        }
        UnlockReleaseBuffer(anchor);
    }
    for (int i = 0; i < plan.count; i++)
    {
        const DliRouteBucket *selected = &plan.buckets[i];
        int position = selected->level - 1;
        int ordinal = selected->ordinal - 1;
        const DliLevelRoot *level;
        DliBucketRoot bucket;
        DliPostingKey key = {0};
        int64 count;

        if (selected->level == 0)
            continue;
        level = byPosition[position];
        bucket = roots[ordinal];
        /* Convert the flattened routing ordinal to the bucket identity
         * within its physical level. */
        key.component = level->component;
        key.bucket = ordinal - startByPosition[position];
        memcpy(key.model, level->modelDigest, sizeof(key.model));
        count = DliVisitPostings(index, &key, bucket.root, query->dim, visit, context);
        if (count != selected->entries)
            ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("DLI routed posting population mismatch")));
        visited += count;
    }
    if (routed != query)
        pfree(routed);
    pfree(plan.buckets);
    pfree(roots);
    pfree(input);
    pfree(levels);
    return visited;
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

typedef struct DliFixtureScore
{
    PGFunction score;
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
    fields[1] = DirectFunctionCall2(state->score, PointerGetDatum(value),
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
    state = (DliFixtureScore) {DliScoreFunction(DliIndexMetric(index)), rsinfo->setDesc, rsinfo->setResult, query};
    DliVisitPostings(index, &key, (BlockNumber) block, query->dim, CollectScore, &state);
    index_close(index, AccessShareLock);
    return (Datum) 0;
}

static void
CountPosting(ItemPointer tid, HalfVector *value, void *context)
{
    /* DliVisitPostings checks and counts entries independently of visitors. */
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_test_stage_hierarchy);
Datum
dli_test_stage_hierarchy(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), AccessExclusiveLock);
    int64 generation = PG_GETARG_INT64(1);
    int64 previousRoot = PG_GETARG_INT64(2);
    int64 previousGeneration = PG_GETARG_INT64(3);
    int dimensions = PG_GETARG_INT32(4);
    DliLevelRoot level = {0};
    bytea *payload = PG_GETARG_BYTEA_PP(7);
    int bucket = PG_GETARG_INT32(8);
    int64 postingRoot = PG_GETARG_INT64(9);
    int count = 0;
    DliLevelRoot *levels = palloc_array(DliLevelRoot, DLI_MAX_LEVELS);
    DliBufferRoot buffer = {0};
    DliBucketRoot *buckets;
    DliPostingKey key = {0};
    int slot = 0;
    BlockNumber root;

    level.component = PG_GETARG_INT64(5);
    level.position = PG_GETARG_INT32(6);
    level.buckets = PG_GETARG_INT32(10);
    if (!DliIsIndex(index) || previousRoot < 0 || previousRoot >= InvalidBlockNumber ||
        (previousRoot == 0) != (previousGeneration == 0) || generation <= previousGeneration ||
        postingRoot <= 0 || postingRoot >= InvalidBlockNumber ||
        level.position < 0 || level.position >= DLI_MAX_LEVELS ||
        level.buckets <= 0 || level.buckets > IVFFLAT_MAX_LISTS ||
        bucket < 0 || bucket >= level.buckets)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("bad DLI hierarchy fixture inputs")));

    if (previousRoot > 0)
    {
        DliLevelRoot *previous = DliReadHierarchy(index, previousRoot, previousGeneration, dimensions, &count, &buffer);
        memcpy(levels, previous, count * sizeof(*levels));
        pfree(previous);
    }
    while (slot < count && levels[slot].position < level.position)
        slot++;
    if (VARSIZE_ANY_EXHDR(payload) == 0)
    {
        /* The scratch driver explicitly requests reuse via an empty payload.
         * Keep the training identity and validate the existing model bytes. */
        LmiModel *existing;
        if (slot == count || levels[slot].position != level.position || levels[slot].buckets != level.buckets)
            ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("DLI model reuse requires a matching occupied level")));
        existing = DliReadLevelModel(index, dimensions, &levels[slot]);
        level.modelComponent = levels[slot].modelComponent;
        level.modelRoot = levels[slot].modelRoot;
        memcpy(level.modelDigest, existing->digest, sizeof(level.modelDigest));
        pfree(existing);
    }
    else
        level.modelRoot = DliWriteLevelModel(index, dimensions, &level,
                                           (unsigned char *) VARDATA_ANY(payload), VARSIZE_ANY_EXHDR(payload));
    key.component = level.component;
    key.bucket = bucket;
    memcpy(key.model, level.modelDigest, sizeof(key.model));
    level.rows = DliVisitPostings(index, &key, postingRoot, dimensions, CountPosting, NULL);
    buckets = palloc0_array(DliBucketRoot, level.buckets);
    for (int i = 0; i < level.buckets; i++)
        buckets[i].root = InvalidBlockNumber;
    buckets[bucket].root = postingRoot;
    buckets[bucket].rows = level.rows;
    level.directory = DliWriteLevelDirectory(index, dimensions, &level, buckets);

    if (slot == count || levels[slot].position != level.position)
    {
        if (count == DLI_MAX_LEVELS)
            elog(ERROR, "no free DLI level position");
        memmove(levels + slot + 1, levels + slot, (count - slot) * sizeof(*levels));
        count++;
    }
    levels[slot] = level;
    root = DliWriteHierarchy(index, generation, dimensions, levels, count, &buffer);
    index_close(index, NoLock);
    PG_RETURN_INT64(root);
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_test_hierarchy_scores);
Datum
dli_test_hierarchy_scores(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), AccessShareLock);
    int64 root = PG_GETARG_INT64(1);
    int64 generation = PG_GETARG_INT64(2);
    HalfVector *query = DatumGetHalfVector(PG_GETARG_DATUM(3));
    int nlevels;
    DliBufferRoot buffer;
    DliLevelRoot *levels;
    ReturnSetInfo *rsinfo;
    DliFixtureScore state;

    if (!DliIsIndex(index) || root <= 0 || root >= InvalidBlockNumber)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("bad DLI hierarchy fixture root")));
    levels = DliReadHierarchy(index, root, generation, query->dim, &nlevels, &buffer);
    InitMaterializedSRF(fcinfo, MAT_SRF_USE_EXPECTED_DESC);
    rsinfo = (ReturnSetInfo *) fcinfo->resultinfo;
    state = (DliFixtureScore) {DliScoreFunction(DliIndexMetric(index)), rsinfo->setDesc, rsinfo->setResult, query};

    for (int i = 0; i < nlevels; i++)
    {
        DliLevelRoot *level = &levels[i];
        LmiModel *model = DliReadLevelModel(index, query->dim, level);
        DliBucketRoot *buckets = DliReadLevelDirectory(index, query->dim, level);
        DliPostingKey key = {0};

        key.component = level->component;
        memcpy(key.model, model->digest, sizeof(key.model));
        for (int b = 0; b < level->buckets; b++)
        {
            if (buckets[b].rows == 0)
                continue;
            key.bucket = b;
            if (DliVisitPostings(index, &key, buckets[b].root, query->dim, CollectScore, &state) != buckets[b].rows)
                ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("DLI posting population mismatch")));
        }
        pfree(buckets);
        pfree(model);
    }
    index_close(index, AccessShareLock);
    return (Datum) 0;
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_test_hierarchy_roots);
Datum
dli_test_hierarchy_roots(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), AccessShareLock);
    int64 root = PG_GETARG_INT64(1);
    int64 generation = PG_GETARG_INT64(2);
    int dimensions = PG_GETARG_INT32(3);
    int count;
    DliBufferRoot buffer;
    DliLevelRoot *levels;
    Datum roots[4 * DLI_MAX_LEVELS];

    if (!DliIsIndex(index) || root <= 0 || root >= InvalidBlockNumber)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("bad DLI hierarchy fixture root")));
    levels = DliReadHierarchy(index, root, generation, dimensions, &count, &buffer);
    for (int i = 0; i < count; i++)
    {
        roots[4 * i] = Int64GetDatum(levels[i].position);
        roots[4 * i + 1] = Int64GetDatum(levels[i].component);
        roots[4 * i + 2] = Int64GetDatum(levels[i].directory);
        roots[4 * i + 3] = Int64GetDatum(levels[i].modelRoot);
    }
    index_close(index, AccessShareLock);
    PG_RETURN_ARRAYTYPE_P(construct_array(roots, 4 * count, INT8OID, sizeof(int64), FLOAT8PASSBYVAL, TYPALIGN_DOUBLE));
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_test_routed_hierarchy_scores);
Datum
dli_test_routed_hierarchy_scores(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), AccessShareLock);
    int64 root = PG_GETARG_INT64(1);
    int64 generation = PG_GETARG_INT64(2);
    HalfVector *query = DatumGetHalfVector(PG_GETARG_DATUM(3));
    ReturnSetInfo *rsinfo;
    DliFixtureScore state;

    if (!DliIsIndex(index) || root <= 0 || root >= InvalidBlockNumber)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("bad DLI hierarchy fixture root")));
    InitMaterializedSRF(fcinfo, MAT_SRF_USE_EXPECTED_DESC);
    rsinfo = (ReturnSetInfo *) fcinfo->resultinfo;
    state = (DliFixtureScore) {DliScoreFunction(DliIndexMetric(index)), rsinfo->setDesc, rsinfo->setResult, query};
    DliVisitTemporalCandidates(index, root, generation, query, PG_GETARG_INT32(4), PG_GETARG_INT64(5),
                        PG_GETARG_BOOL(6), PG_GETARG_BOOL(7), CollectScore, &state, NULL);
    index_close(index, AccessShareLock);
    return (Datum) 0;
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_test_mutable_buffer);
Datum
dli_test_mutable_buffer(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), RowExclusiveLock);
    BlockNumber root;

    if (!DliIsIndex(index))
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("expected a DLI index")));
    root = DliCreateMutableBuffer(index, PG_GETARG_INT64(1), PG_GETARG_INT32(2));
    index_close(index, RowExclusiveLock);
    PG_RETURN_INT64(root);
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_test_append_buffer);
Datum
dli_test_append_buffer(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), RowExclusiveLock);
    int64 root = PG_GETARG_INT64(1);
    DliPostingInput input;

    if (!DliIsIndex(index) || root <= 0 || root >= InvalidBlockNumber)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("bad DLI buffer fixture root")));
    memcpy(&input.tid, PG_GETARG_POINTER(3), sizeof(input.tid));
    input.value = DatumGetHalfVector(PG_GETARG_DATUM(4));
    DliAppendMutableBuffer(index, root, PG_GETARG_INT64(2), input.value->dim, &input);
    index_close(index, RowExclusiveLock);
    PG_RETURN_VOID();
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_test_score_buffer);
Datum
dli_test_score_buffer(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), AccessShareLock);
    int64 root = PG_GETARG_INT64(1);
    HalfVector *query = DatumGetHalfVector(PG_GETARG_DATUM(3));
    ReturnSetInfo *rsinfo;
    DliFixtureScore state;

    if (!DliIsIndex(index) || root <= 0 || root >= InvalidBlockNumber)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("bad DLI buffer fixture root")));
    InitMaterializedSRF(fcinfo, MAT_SRF_USE_EXPECTED_DESC);
    rsinfo = (ReturnSetInfo *) fcinfo->resultinfo;
    state = (DliFixtureScore) {DliScoreFunction(DliIndexMetric(index)), rsinfo->setDesc, rsinfo->setResult, query};
    DliVisitMutableBuffer(index, root, PG_GETARG_INT64(2), query->dim, CollectScore, &state);
    index_close(index, AccessShareLock);
    return (Datum) 0;
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_test_hierarchy_bind_buffer);
Datum
dli_test_hierarchy_bind_buffer(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), AccessExclusiveLock);
    int64 previousRoot = PG_GETARG_INT64(1);
    int64 previousGeneration = PG_GETARG_INT64(2);
    int64 generation = PG_GETARG_INT64(3);
    int dimensions = PG_GETARG_INT32(4);
    int64 bufferRoot = PG_GETARG_INT64(5);
    DliBufferRoot oldBuffer;
    DliBufferRoot buffer;
    DliBufferState state;
    DliLevelRoot *levels;
    Buffer anchor;
    BlockNumber root;
    int count;

    if (!DliIsIndex(index) || previousRoot <= 0 || previousRoot >= InvalidBlockNumber ||
        generation <= previousGeneration || bufferRoot <= 0 || bufferRoot >= InvalidBlockNumber)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("bad DLI mixed fixture identity")));
    levels = DliReadHierarchy(index, previousRoot, previousGeneration, dimensions, &count, &oldBuffer);
    buffer.root = bufferRoot;
    buffer.component = PG_GETARG_INT64(6);
    anchor = LockBufferState(index, buffer.root, buffer.component, dimensions, BUFFER_LOCK_SHARE, &state);
    UnlockReleaseBuffer(anchor);
    root = DliWriteHierarchy(index, generation, dimensions, levels, count, &buffer);
    index_close(index, NoLock);
    PG_RETURN_INT64(root);
}

typedef struct DliFixtureDead
{
    Datum *tids;
    int count;
} DliFixtureDead;

static bool
FixtureDeadTid(ItemPointer tid, void *context)
{
    DliFixtureDead *sample = context;

    for (int i = 0; i < sample->count; i++)
        if (ItemPointerEquals(tid, (ItemPointer) DatumGetPointer(sample->tids[i])))
            return true;
    return false;
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_test_prune_postings);
Datum
dli_test_prune_postings(PG_FUNCTION_ARGS)
{
    Relation index = index_open(PG_GETARG_OID(0), AccessExclusiveLock);
    int64 root = PG_GETARG_INT64(1);
    int64 component = PG_GETARG_INT64(2);
    int dimensions = PG_GETARG_INT32(5);
    DliFixtureDead sample;
    DliPostingPruneStats stats;
    Datum result[3];

    if (!DliIsIndex(index) || root <= 0 || root >= InvalidBlockNumber)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("bad DLI prune fixture root")));
    ReadItems(PG_GETARG_ARRAYTYPE_P(6), TIDOID, &sample.tids, &sample.count);
    if (PG_GETARG_BOOL(7))
        stats = DliPruneMutableBuffer(index, root, component, dimensions, FixtureDeadTid, &sample);
    else
    {
        DliPostingKey key = MakeKey(component, PG_GETARG_INT32(3), PG_GETARG_BYTEA_PP(4));

        stats = DliPrunePostings(index, &key, root, dimensions, NULL, FixtureDeadTid, &sample);
    }
    index_close(index, NoLock);
    result[0] = Int64GetDatum(stats.slots);
    result[1] = Int64GetDatum(stats.live);
    result[2] = Int64GetDatum(stats.removed);
    PG_RETURN_ARRAYTYPE_P(construct_array_builtin(result, lengthof(result), INT8OID));
}
