/* Mutable TID-only chains. TIDs enter the visible census via the table AM. */
#include "postgres.h"

#include "access/generic_xlog.h"
#include "storage/bufmgr.h"
#include "storage/lmgr.h"
#include "miscadmin.h"
#include "port/pg_crc32c.h"
#include "utils/rel.h"

#include "ivfflat.h"
#include "cli_postings.h"

#define CLI_POSTING_MAGIC 0x434c4950
#define CLI_POSTING_VERSION 1
#define CLI_POSTING_ANCHOR 1
#define CLI_POSTING_DATA 2
#define CLI_POSTING_START MAXALIGN(SizeOfPageHeaderData)

typedef struct CliPostingPage
{
    uint32 magic;
    uint16 version;
    uint16 kind;
    Oid owner;
    RelFileLocator locator;
    uint64 bucket;
    BlockNumber anchor;
    BlockNumber self;
    BlockNumber next;              /* Head on an anchor, older page otherwise. */
    uint16 entries;                /* Data pages only. Includes tombstones. */
    uint64 slots;                  /* Anchor only. Includes tombstones. */
    pg_crc32c checksum;
} CliPostingPage;

#define CLI_POSTING_CAPACITY \
    ((BLCKSZ - CLI_POSTING_START - sizeof(CliPostingPage)) / sizeof(ItemPointerData))

static void
BadPosting(BlockNumber block)
{
    ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED),
                    errmsg("invalid CLI posting page at block %u", block)));
}

static bool
ValidTid(ItemPointer tid)
{
    return ItemPointerIsValid(tid) &&
        BlockNumberIsValid(ItemPointerGetBlockNumberNoCheck(tid)) &&
        ItemPointerGetOffsetNumberNoCheck(tid) <= MaxOffsetNumber;
}

static bool
IsTombstone(const ItemPointerData *tid)
{
    static const ItemPointerData empty = {0};

    return memcmp(tid, &empty, sizeof(*tid)) == 0;
}

static char *
PostingItems(Page page)
{
    return (char *) PageGetContents(page) + sizeof(CliPostingPage);
}

static pg_crc32c
PostingChecksum(const CliPostingPage *header, const char *items)
{
    pg_crc32c checksum;

    INIT_CRC32C(checksum);
    COMP_CRC32C(checksum, header, offsetof(CliPostingPage, checksum));
    COMP_CRC32C(checksum, items, header->entries * sizeof(ItemPointerData));
    FIN_CRC32C(checksum);
    return checksum;
}

static void
StoreHeader(Page page, CliPostingPage *header)
{
    header->checksum = PostingChecksum(header, PostingItems(page));
    memcpy(PageGetContents(page), header, sizeof(*header));
    ((PageHeader) page)->pd_lower = CLI_POSTING_START + sizeof(*header) +
        header->entries * sizeof(ItemPointerData);
}

static void
ReadHeader(Relation index, Buffer buffer, CliPostingChain chain, bool anchor,
           CliPostingPage *header)
{
    BlockNumber block = BufferGetBlockNumber(buffer);
    Page page = BufferGetPage(buffer);
    PageHeader bounds = (PageHeader) page;

    if (PageIsNew(page) || bounds->pd_lower < CLI_POSTING_START + sizeof(*header) ||
        bounds->pd_lower > BLCKSZ || bounds->pd_special != BLCKSZ ||
        bounds->pd_upper != BLCKSZ)
        BadPosting(block);
    memcpy(header, PageGetContents(page), sizeof(*header));
    if (header->magic != CLI_POSTING_MAGIC || header->version != CLI_POSTING_VERSION ||
        header->kind != (anchor ? CLI_POSTING_ANCHOR : CLI_POSTING_DATA) ||
        header->owner != RelationGetRelid(index) ||
        !RelFileLocatorEquals(header->locator, index->rd_locator) ||
        header->bucket != chain.bucket || header->anchor != chain.anchor ||
        header->self != block || header->entries > CLI_POSTING_CAPACITY ||
        CLI_POSTING_START + sizeof(*header) +
        header->entries * sizeof(ItemPointerData) != bounds->pd_lower ||
        (BlockNumberIsValid(header->next) && header->next <= chain.anchor) ||
        (anchor && (header->entries != 0 ||
                    (header->slots != 0) != BlockNumberIsValid(header->next))) ||
        (!anchor && (header->entries == 0 || header->slots != 0 ||
                     (BlockNumberIsValid(header->next) && header->next >= block))) ||
        !EQ_CRC32C(header->checksum, PostingChecksum(header, PostingItems(page))))
        BadPosting(block);
}

static Buffer
ReadLocked(Relation index, BlockNumber block, int mode)
{
    Buffer buffer;

    if (block == 0 || !BlockNumberIsValid(block) || block >= RelationGetNumberOfBlocks(index))
        BadPosting(block);
    buffer = ReadBuffer(index, block);
    LockBuffer(buffer, mode);
    return buffer;
}

static void
InitHeader(CliPostingPage *header, Relation index, CliPostingChain chain,
           BlockNumber self, uint16 kind)
{
    memset(header, 0, sizeof(*header));
    header->magic = CLI_POSTING_MAGIC;
    header->version = CLI_POSTING_VERSION;
    header->kind = kind;
    header->owner = RelationGetRelid(index);
    header->locator = index->rd_locator;
    header->bucket = chain.bucket;
    header->anchor = chain.anchor;
    header->self = self;
    header->next = InvalidBlockNumber;
}

static void
RequireWAL(Relation index)
{
    if (index->rd_rel->relpersistence != RELPERSISTENCE_PERMANENT ||
        !RelationNeedsWAL(index))
        ereport(ERROR, (errcode(ERRCODE_FEATURE_NOT_SUPPORTED),
                        errmsg("CLI posting chains require a WAL-logged index")));
}

/* IvfflatNewBuffer leaves relation locking to its caller. Without it, two
 * concurrent appends to different chains can be given the same block. */
static Buffer
NewPostingBuffer(Relation index)
{
    Buffer buffer;

    LockRelationForExtension(index, ExclusiveLock);
    buffer = IvfflatNewBuffer(index, MAIN_FORKNUM);
    UnlockRelationForExtension(index, ExclusiveLock);
    return buffer;
}

CliPostingChain
CliCreatePostingChain(Relation index, uint64 bucket)
{
    CliPostingChain chain;
    CliPostingPage header;
    GenericXLogState *wal;
    Buffer buffer;
    Page page;

    RequireWAL(index);
    if (RelationGetNumberOfBlocks(index) == 0)
        elog(ERROR, "CLI posting chains require an initialized metapage");
    buffer = NewPostingBuffer(index);
    chain.bucket = bucket;
    chain.anchor = BufferGetBlockNumber(buffer);
    InitHeader(&header, index, chain, chain.anchor, CLI_POSTING_ANCHOR);

    wal = GenericXLogStart(index);
    page = GenericXLogRegisterBuffer(wal, buffer, GENERIC_XLOG_FULL_IMAGE);
    PageInit(page, BLCKSZ, 0);
    StoreHeader(page, &header);
    GenericXLogFinish(wal);
    UnlockReleaseBuffer(buffer);
    return chain;
}

void
CliAppendPosting(Relation index, CliPostingChain chain, ItemPointer tid)
{
    Buffer anchor;
    Buffer head = InvalidBuffer;
    CliPostingPage directory;
    CliPostingPage data;
    GenericXLogState *wal;
    bool extend = true;
    Page page;

    RequireWAL(index);
    if (!ValidTid(tid))
        elog(ERROR, "invalid heap TID for CLI posting append");
    anchor = ReadLocked(index, chain.anchor, BUFFER_LOCK_EXCLUSIVE);
    ReadHeader(index, anchor, chain, true, &directory);
    if (directory.slots == PG_UINT64_MAX)
        elog(ERROR, "CLI posting count overflow");
    if (BlockNumberIsValid(directory.next))
    {
        head = ReadLocked(index, directory.next, BUFFER_LOCK_EXCLUSIVE);
        ReadHeader(index, head, chain, false, &data);
        extend = data.entries == CLI_POSTING_CAPACITY;
        if (extend)
            UnlockReleaseBuffer(head);
    }
    if (extend)
    {
        head = NewPostingBuffer(index);
        InitHeader(&data, index, chain, BufferGetBlockNumber(head), CLI_POSTING_DATA);
        data.next = directory.next;
        directory.next = data.self;
    }

    /* An append always WAL-logs its slot and anchor count together. A new
     * head also needs a full image in the same record as its incoming link. */
    wal = GenericXLogStart(index);
    page = GenericXLogRegisterBuffer(wal, head, extend ? GENERIC_XLOG_FULL_IMAGE : 0);
    if (extend)
        PageInit(page, BLCKSZ, 0);
    memcpy(PostingItems(page) + data.entries * sizeof(*tid), tid, sizeof(*tid));
    data.entries++;
    StoreHeader(page, &data);
    page = GenericXLogRegisterBuffer(wal, anchor, 0);
    directory.slots++;
    StoreHeader(page, &directory);
    GenericXLogFinish(wal);
    UnlockReleaseBuffer(head);
    UnlockReleaseBuffer(anchor);
}

CliPostingCounts
CliVisitPostings(Relation index, CliPostingChain chain, CliPostingVisitor visit, void *context)
{
    CliPostingCounts counts = {0};
    CliPostingPage directory;
    Buffer anchor = ReadLocked(index, chain.anchor, BUFFER_LOCK_SHARE);
    BlockNumber block;
    ItemPointerData *copy = palloc_array(ItemPointerData, CLI_POSTING_CAPACITY);

    ReadHeader(index, anchor, chain, true, &directory);
    block = directory.next;
    while (BlockNumberIsValid(block))
    {
        CliPostingPage data;
        Buffer buffer;

        CHECK_FOR_INTERRUPTS();
        buffer = ReadLocked(index, block, BUFFER_LOCK_SHARE);
        ReadHeader(index, buffer, chain, false, &data);
        memcpy(copy, PostingItems(BufferGetPage(buffer)), data.entries * sizeof(*copy));
        UnlockReleaseBuffer(buffer);
        /* The anchor is held only across the mutable head copy. Older
         * pages cannot grow. No index content lock spans a heap probe. */
        if (BufferIsValid(anchor))
        {
            UnlockReleaseBuffer(anchor);
            anchor = InvalidBuffer;
        }
        for (int i = 0; i < data.entries; i++)
        {
            if (IsTombstone(&copy[i]))
                counts.tombstones++;
            else if (!ValidTid(&copy[i]))
                BadPosting(block);
            else if (visit != NULL)
                visit(&copy[i], context);
        }
        counts.slots += data.entries;
        block = data.next;
    }
    if (BufferIsValid(anchor))
        UnlockReleaseBuffer(anchor);
    pfree(copy);
    if (counts.slots != directory.slots)
        BadPosting(chain.anchor);
    return counts;
}

CliPostingCounts
CliPrunePostings(Relation index, CliPostingChain chain, IndexBulkDeleteCallback isDead,
                 void *context)
{
    CliPostingCounts counts = {0};
    CliPostingPage directory;
    Buffer anchor;
    BlockNumber block;

    RequireWAL(index);
    anchor = ReadLocked(index, chain.anchor, BUFFER_LOCK_SHARE);
    ReadHeader(index, anchor, chain, true, &directory);
    UnlockReleaseBuffer(anchor);
    block = directory.next;
    while (BlockNumberIsValid(block))
    {
        CliPostingPage data;
        Buffer buffer;
        const char *items;
        GenericXLogState *wal = NULL;
        Page change = NULL;

        CHECK_FOR_INTERRUPTS();
        buffer = ReadLocked(index, block, BUFFER_LOCK_EXCLUSIVE);
        ReadHeader(index, buffer, chain, false, &data);
        items = PostingItems(BufferGetPage(buffer));
        for (int i = 0; i < data.entries; i++)
        {
            ItemPointerData tid;

            memcpy(&tid, items + i * sizeof(tid), sizeof(tid));
            if (IsTombstone(&tid))
                counts.tombstones++;
            else if (!ValidTid(&tid))
                BadPosting(block);
            else if (isDead(&tid, context))
            {
                if (wal == NULL)
                {
                    wal = GenericXLogStart(index);
                    change = GenericXLogRegisterBuffer(wal, buffer, 0);
                }
                memset(PostingItems(change) + i * sizeof(tid), 0, sizeof(tid));
                counts.tombstones++;
            }
        }
        if (wal != NULL)
        {
            StoreHeader(change, &data);
            GenericXLogFinish(wal);
        }
        UnlockReleaseBuffer(buffer);
        counts.slots += data.entries;
        block = data.next;
    }
    return counts;
}
