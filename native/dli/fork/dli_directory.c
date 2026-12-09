/* Immutable directories for temporal halfvec levels. Publication is separate. */
#include "postgres.h"

#include "access/generic_xlog.h"
#include "common/sha2.h"
#include "miscadmin.h"
#include "port/pg_crc32c.h"
#include "utils/rel.h"

#include "ivfflat.h"
#include "lmi_router.h"
#include "dli_directory.h"

#define DLI_DIRECTORY_MAGIC 0x444c4944
#define DLI_DIRECTORY_VERSION 3
#define DLI_DIRECTORY_START MAXALIGN(SizeOfPageHeaderData)

typedef struct DliDirectoryHeader
{
    uint32 magic;
    uint16 version;
    uint16 kind;
    Oid owner;
    RelFileLocator locator;
    BlockNumber self;
    BlockNumber next;
    BlockNumber modelRoot;
    BlockNumber bufferRoot;
    int64 identity;
    int64 bufferComponent;
    int64 modelComponent;
    int64 rows;
    int32 dimensions;
    int32 first;
    int32 count;
    int32 total;
    uint8 modelDigest[PG_SHA256_DIGEST_LENGTH];
    pg_crc32c crc;
} DliDirectoryHeader;

#define DLI_DIRECTORY_CAPACITY (BLCKSZ - DLI_DIRECTORY_START - sizeof(DliDirectoryHeader))

StaticAssertDecl(DLI_MAX_LEVELS * sizeof(DliLevelRoot) <= DLI_DIRECTORY_CAPACITY,
                 "all supported DLI levels must fit in the hierarchy page");

static pg_crc32c
DirectoryChecksum(const DliDirectoryHeader *header, const void *payload, Size bytes)
{
    pg_crc32c crc;

    INIT_CRC32C(crc);
    COMP_CRC32C(crc, header, offsetof(DliDirectoryHeader, crc));
    COMP_CRC32C(crc, payload, bytes);
    FIN_CRC32C(crc);
    return crc;
}

static bool
ValidRoot(BlockNumber block, BlockNumber limit)
{
    return block > 0 && block < limit;
}

static void
BadDirectory(void)
{
    ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED), errmsg("invalid DLI hierarchy or level directory")));
}

static void
CheckBufferRoot(const DliBufferRoot *buffer, BlockNumber limit)
{
    /* A durable hierarchy may omit the buffer only for a read-only control. */
    if (buffer->root == 0 && buffer->component == 0)
        return;
    if (!ValidRoot(buffer->root, limit) || buffer->component <= 0)
        BadDirectory();
}

static void
CheckDimensions(int dimensions)
{
    if (dimensions < 1 || dimensions > IVFFLAT_MAX_DIM)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("invalid DLI directory dimensions")));
}

static void
CheckLevel(const DliLevelRoot *level, BlockNumber limit)
{
    if (level->position < 0 || level->position >= DLI_MAX_LEVELS ||
        level->component <= 0 || level->modelComponent <= 0 || level->rows <= 0 || level->buckets <= 0 ||
        level->buckets > IVFFLAT_MAX_LISTS || !ValidRoot(level->modelRoot, limit))
        BadDirectory();
}

static void
CheckBuckets(const DliLevelRoot *level, const DliBucketRoot *buckets, BlockNumber limit)
{
    int64 total = 0;

    for (int i = 0; i < level->buckets; i++)
    {
        const DliBucketRoot *bucket = &buckets[i];

        if (bucket->rows < 0 || bucket->rows > level->rows - total ||
            (bucket->rows == 0 ? BlockNumberIsValid(bucket->root) : !ValidRoot(bucket->root, limit)))
            BadDirectory();
        total += bucket->rows;
    }
    if (total != level->rows)
        BadDirectory();
}

static void
CheckLevels(const DliLevelRoot *levels, int count, BlockNumber limit)
{
    for (int i = 0; i < count; i++)
    {
        CheckLevel(&levels[i], limit);
        if (!ValidRoot(levels[i].directory, limit) ||
            levels[i].modelRoot >= levels[i].directory ||
            (i > 0 && levels[i - 1].position >= levels[i].position))
            BadDirectory();
        for (int j = 0; j < i; j++)
            if (levels[j].component == levels[i].component ||
                levels[j].directory == levels[i].directory)
                BadDirectory();
    }
}

static BlockNumber
WritePage(Relation index, DliDirectoryHeader *header, const void *data, Size bytes)
{
    Buffer buffer;
    GenericXLogState *wal;
    Page page;
    char *payload;

    if (!RelationNeedsWAL(index))
        ereport(ERROR, (errcode(ERRCODE_FEATURE_NOT_SUPPORTED), errmsg("DLI directories require a logged index")));
    buffer = IvfflatNewBuffer(index, MAIN_FORKNUM);
    header->magic = DLI_DIRECTORY_MAGIC;
    header->version = DLI_DIRECTORY_VERSION;
    header->owner = RelationGetRelid(index);
    header->locator = index->rd_locator;
    header->self = BufferGetBlockNumber(buffer);
    header->crc = DirectoryChecksum(header, data, bytes);

    wal = GenericXLogStart(index);
    page = GenericXLogRegisterBuffer(wal, buffer, GENERIC_XLOG_FULL_IMAGE);
    PageInit(page, BLCKSZ, 0);
    payload = (char *) PageGetContents(page);
    memcpy(payload, header, sizeof(*header));
    if (bytes > 0)
        memcpy(payload + sizeof(*header), data, bytes);
    ((PageHeader) page)->pd_lower = DLI_DIRECTORY_START + sizeof(*header) + bytes;
    GenericXLogFinish(wal);
    UnlockReleaseBuffer(buffer);
    return header->self;
}

static void
ReadPageImage(Relation index, Page page, BlockNumber block, int kind, int64 identity,
              int dimensions, int maximum, Size width, DliDirectoryHeader *header, void *output)
{
    PageHeader bounds = (PageHeader) page;
    const char *payload;
    Size bytes;

    if (PageIsNew(page) || bounds->pd_lower < DLI_DIRECTORY_START + sizeof(*header) ||
        bounds->pd_lower > BLCKSZ || bounds->pd_upper != BLCKSZ || bounds->pd_special != BLCKSZ)
        BadDirectory();
    memcpy(header, PageGetContents(page), sizeof(*header));
    if (header->count < 0 || header->count > maximum || header->count > DLI_DIRECTORY_CAPACITY / width)
        BadDirectory();
    bytes = header->count * width;
    payload = (const char *) PageGetContents(page) + sizeof(*header);
    if (header->magic != DLI_DIRECTORY_MAGIC || header->version != DLI_DIRECTORY_VERSION ||
        header->kind != kind || header->owner != RelationGetRelid(index) ||
        (kind != DLI_HIERARCHY && header->bufferRoot != 0) ||
        (kind != DLI_HIERARCHY && header->bufferComponent != 0 &&
         (kind != DLI_LEVEL_DIRECTORY || header->first != 0 ||
          header->bufferComponent < 0 || header->bufferComponent - 1 > header->rows)) ||
        !RelFileLocatorEquals(header->locator, index->rd_locator) || header->self != block ||
        header->identity != identity || header->dimensions != dimensions ||
        (BlockNumberIsValid(header->next) && !ValidRoot(header->next, block)) ||
        DLI_DIRECTORY_START + sizeof(*header) + bytes != bounds->pd_lower ||
        !EQ_CRC32C(header->crc, DirectoryChecksum(header, payload, bytes)))
        BadDirectory();
    if (bytes > 0 && output != NULL)
        memcpy(output, payload, bytes);
}

static void
ReadPage(Relation index, BlockNumber block, int kind, int64 identity, int dimensions,
         int maximum, Size width, DliDirectoryHeader *header, void *output)
{
    Buffer buffer;

    if (!ValidRoot(block, RelationGetNumberOfBlocks(index)))
        BadDirectory();
    buffer = ReadBuffer(index, block);
    LockBuffer(buffer, BUFFER_LOCK_SHARE);
    ReadPageImage(index, BufferGetPage(buffer), block, kind, identity,
                  dimensions, maximum, width, header, output);
    UnlockReleaseBuffer(buffer);
}

/* False means the caller must validate a possible aborted sealed image.
 * A directory image with the wrong kind or identity is always rejected. */
bool
DliReadRetiredMetadataImage(Relation index, Page page, BlockNumber block,
                            int kind, int64 identity, int dimensions)
{
    DliDirectoryHeader header;
    uint32 magic;
    Size width;

    memcpy(&magic, PageGetContents(page), sizeof(magic));
    if (magic != DLI_DIRECTORY_MAGIC)
        return false;
    width = kind == DLI_HIERARCHY ? sizeof(DliLevelRoot) :
        kind == DLI_LEVEL_DIRECTORY ? sizeof(DliBucketRoot) : 1;
    ReadPageImage(index, page, block, kind, identity, dimensions,
                  DLI_DIRECTORY_CAPACITY / width, width, &header, NULL);
    return true;
}

BlockNumber
DliWriteLevelModel(Relation index, int dimensions, DliLevelRoot *level,
                   unsigned char *raw, Size bytes)
{
    DliDirectoryHeader header = {0};
    LmiModel *model;

    CheckDimensions(dimensions);
    if (level->component <= 0)
        BadDirectory();
    model = LmiDecode(raw, bytes, dimensions, level->buckets);

    header.kind = DLI_LEVEL_MODEL;
    /* A trained model survives later posting-component replacement. */
    level->modelComponent = level->component;
    header.identity = level->modelComponent;
    header.dimensions = dimensions;
    header.next = InvalidBlockNumber;
    header.modelRoot = InvalidBlockNumber;
    header.total = bytes;
    memcpy(level->modelDigest, model->digest, sizeof(level->modelDigest));
    memcpy(header.modelDigest, model->digest, sizeof(header.modelDigest));
    pfree(model);

    for (int end = bytes; end > 0; end = header.first)
    {
        CHECK_FOR_INTERRUPTS();
        header.first = Max(0, end - (int) DLI_DIRECTORY_CAPACITY);
        header.count = end - header.first;
        header.next = WritePage(index, &header, raw + header.first, header.count);
    }
    return header.self;
}

LmiModel *
DliReadLevelModelWithPages(Relation index, int dimensions, const DliLevelRoot *level,
                           DliBlockVisitor visit, void *context)
{
    BlockNumber block = level->modelRoot;
    unsigned char *raw = NULL;
    int offset = 0;
    int bytes = 0;
    LmiModel *model;

    CheckDimensions(dimensions);
    CheckLevel(level, RelationGetNumberOfBlocks(index));
    do
    {
        DliDirectoryHeader header;
        unsigned char chunk[DLI_DIRECTORY_CAPACITY];

        CHECK_FOR_INTERRUPTS();
        ReadPage(index, block, DLI_LEVEL_MODEL, level->modelComponent, dimensions,
                 DLI_DIRECTORY_CAPACITY, 1, &header, chunk);
        if (header.first != offset || header.count <= 0 ||
            header.total < 16 || header.total > LMI_MAX_BYTES ||
            header.first > header.total - header.count ||
            memcmp(header.modelDigest, level->modelDigest, sizeof(header.modelDigest)) != 0)
            BadDirectory();
        if (raw == NULL)
        {
            bytes = header.total;
            raw = palloc(bytes);
        }
        if (header.total != bytes)
            BadDirectory();
        if (visit != NULL)
            visit(block, context);
        memcpy(raw + offset, chunk, header.count);
        offset += header.count;
        block = header.next;
    } while (BlockNumberIsValid(block));

    if (offset != bytes)
        BadDirectory();
    model = LmiDecode(raw, bytes, dimensions, level->buckets);
    if (memcmp(model->digest, level->modelDigest, sizeof(model->digest)))
        BadDirectory();
    pfree(raw);
    model->raw = NULL;
    model->half_input = true;
    return model;
}

/* Read the first chunk to price the model and directory without following
 * either chain. The executor is responsible for validating their full contents. */
int
DliEstimateRouterIO(Relation index, int dimensions, const DliLevelRoot *level,
                    int *modelBytes)
{
    DliDirectoryHeader header;
    unsigned char chunk[DLI_DIRECTORY_CAPACITY];

    ReadPage(index, level->modelRoot, DLI_LEVEL_MODEL, level->modelComponent, dimensions,
             DLI_DIRECTORY_CAPACITY, 1, &header, chunk);
    if (header.first != 0 || header.count <= 0 || header.count > header.total ||
        header.total < 16 || header.total > LMI_MAX_BYTES ||
        memcmp(header.modelDigest, level->modelDigest, sizeof(header.modelDigest)) != 0)
        BadDirectory();

    *modelBytes = header.total;
    return (header.total + DLI_DIRECTORY_CAPACITY - 1) / DLI_DIRECTORY_CAPACITY +
        (level->buckets - 1) / (DLI_DIRECTORY_CAPACITY / sizeof(DliBucketRoot)) + 1;
}

LmiModel *
DliReadLevelModel(Relation index, int dimensions, const DliLevelRoot *level)
{
    return DliReadLevelModelWithPages(index, dimensions, level, NULL, NULL);
}

BlockNumber
DliWriteLevelDirectory(Relation index, int dimensions, const DliLevelRoot *level,
                       const DliBucketRoot *buckets)
{
    BlockNumber limit = RelationGetNumberOfBlocks(index);
    int capacity = DLI_DIRECTORY_CAPACITY / sizeof(DliBucketRoot);
    DliDirectoryHeader header = {0};
    DliBucketRoot items[DLI_DIRECTORY_CAPACITY / sizeof(DliBucketRoot)];

    CheckDimensions(dimensions);
    CheckLevel(level, limit);
    CheckBuckets(level, buckets, limit);
    header.kind = DLI_LEVEL_DIRECTORY;
    header.modelComponent = level->modelComponent;
    header.next = InvalidBlockNumber;
    header.modelRoot = level->modelRoot;
    header.identity = level->component;
    header.rows = level->rows;
    header.dimensions = dimensions;
    header.total = level->buckets;
    memcpy(header.modelDigest, level->modelDigest, sizeof(header.modelDigest));

    /* Copy fields into zeroed storage so padding is deterministic on disk. */
    for (int end = level->buckets; end > 0; end = header.first)
    {
        CHECK_FOR_INTERRUPTS();
        header.first = Max(0, end - capacity);
        header.count = end - header.first;
        /* Only an opt-in root uses this field. Store live+1 so an old
         * directory and a tracked directory with no survivors differ. */
        if (header.first == 0 && index->rd_options != NULL &&
            ((IvfflatOptions *) index->rd_options)->track_live)
        {
            if (level->rows == PG_INT64_MAX)
                BadDirectory();
            header.bufferComponent = level->rows + 1;
        }
        memset(items, 0, header.count * sizeof(*items));
        for (int i = 0; i < header.count; i++)
        {
            items[i].root = buckets[header.first + i].root;
            items[i].rows = buckets[header.first + i].rows;
        }
        header.next = WritePage(index, &header, items, header.count * sizeof(*items));
    }
    return header.self;
}

static DliBucketRoot *
ReadLevelDirectory(Relation index, int dimensions, const DliLevelRoot *level,
                   DliBlockVisitor visit, void *context, int64 *live)
{
    BlockNumber block = level->directory;
    int offset = 0;
    DliBucketRoot *buckets;

    CheckDimensions(dimensions);
    CheckLevel(level, RelationGetNumberOfBlocks(index));
    if (!ValidRoot(level->modelRoot, block))
        BadDirectory();
    buckets = palloc_array(DliBucketRoot, level->buckets);
    do
    {
        DliDirectoryHeader header;

        CHECK_FOR_INTERRUPTS();
        ReadPage(index, block, DLI_LEVEL_DIRECTORY, level->component, dimensions,
                 level->buckets - offset, sizeof(*buckets), &header, buckets + offset);
        if (header.first != offset || header.count <= 0 || header.total != level->buckets ||
            header.rows != level->rows || header.modelRoot != level->modelRoot ||
            header.modelComponent != level->modelComponent ||
            memcmp(header.modelDigest, level->modelDigest, sizeof(header.modelDigest)) != 0)
            BadDirectory();
        if (offset == 0 && live != NULL)
            *live = header.bufferComponent - 1;
        if (visit != NULL)
            visit(block, context);
        offset += header.count;
        block = header.next;
    } while (BlockNumberIsValid(block));
    if (offset != level->buckets)
        BadDirectory();
    CheckBuckets(level, buckets, level->directory);
    return buckets;
}

DliBucketRoot *
DliReadLevelDirectoryWithPages(Relation index, int dimensions, const DliLevelRoot *level,
                               DliBlockVisitor visit, void *context)
{
    return ReadLevelDirectory(index, dimensions, level, visit, context, NULL);
}

DliBucketRoot *
DliReadTrackedLevelDirectory(Relation index, int dimensions, const DliLevelRoot *level,
                             int64 *live)
{
    return ReadLevelDirectory(index, dimensions, level, NULL, NULL, live);
}

/* Caller already holds an exclusive posting-page lock. No directory
 * reader takes a posting-page lock while keeping the directory locked.
 * Enlist both pages in the same Generic WAL record and return this locked
 * pin so the caller can release it only after GenericXLogFinish. */
Buffer
DliDecrementLevelPopulation(Relation index, int dimensions, const DliLevelRoot *level,
                            int removed, GenericXLogState *wal)
{
    Buffer buffer = ReadBuffer(index, level->directory);
    DliDirectoryHeader header;
    Page page;
    char *payload;

    LockBuffer(buffer, BUFFER_LOCK_EXCLUSIVE);
    ReadPageImage(index, BufferGetPage(buffer), level->directory, DLI_LEVEL_DIRECTORY,
                  level->component, dimensions, level->buckets, sizeof(DliBucketRoot),
                  &header, NULL);
    if (header.first != 0 || header.total != level->buckets || header.rows != level->rows ||
        header.modelRoot != level->modelRoot || header.modelComponent != level->modelComponent ||
        memcmp(header.modelDigest, level->modelDigest, sizeof(header.modelDigest)) != 0 ||
        header.bufferComponent <= removed)
        BadDirectory();
    page = GenericXLogRegisterBuffer(wal, buffer, 0);
    payload = (char *) PageGetContents(page) + sizeof(header);
    header.bufferComponent -= removed;
    header.crc = DirectoryChecksum(&header, payload, header.count * sizeof(DliBucketRoot));
    memcpy(PageGetContents(page), &header, sizeof(header));
    return buffer;
}

DliBucketRoot *
DliReadLevelDirectory(Relation index, int dimensions, const DliLevelRoot *level)
{
    return DliReadLevelDirectoryWithPages(index, dimensions, level, NULL, NULL);
}

BlockNumber
DliWriteHierarchy(Relation index, int64 generation, int dimensions,
                  const DliLevelRoot *levels, int nlevels, const DliBufferRoot *buffer)
{
    DliDirectoryHeader header = {0};
    DliLevelRoot items[DLI_MAX_LEVELS] = {0};
    BlockNumber blocks = RelationGetNumberOfBlocks(index);

    CheckDimensions(dimensions);
    if (generation <= 0 || nlevels < 0 || nlevels > DLI_MAX_LEVELS)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("invalid DLI hierarchy configuration")));
    CheckLevels(levels, nlevels, blocks);
    CheckBufferRoot(buffer, blocks);
    header.bufferRoot = buffer->root;
    header.bufferComponent = buffer->component;
    for (int i = 0; i < nlevels; i++)
    {
        if (levels[i].component == buffer->component)
            BadDirectory();
        items[i].component = levels[i].component;
        items[i].modelComponent = levels[i].modelComponent;
        items[i].rows = levels[i].rows;
        items[i].directory = levels[i].directory;
        items[i].modelRoot = levels[i].modelRoot;
        items[i].position = levels[i].position;
        items[i].buckets = levels[i].buckets;
        memcpy(items[i].modelDigest, levels[i].modelDigest, sizeof(items[i].modelDigest));
        pfree(DliReadLevelDirectory(index, dimensions, &items[i]));
    }

    header.kind = DLI_HIERARCHY;
    header.next = InvalidBlockNumber;
    header.modelRoot = InvalidBlockNumber;
    header.identity = generation;
    header.dimensions = dimensions;
    header.count = header.total = nlevels;
    return WritePage(index, &header, items, nlevels * sizeof(*items));
}

DliLevelRoot *
DliReadHierarchy(Relation index, BlockNumber root, int64 generation, int dimensions, int *nlevels, DliBufferRoot *buffer)
{
    DliDirectoryHeader header;
    DliLevelRoot *levels = palloc_array(DliLevelRoot, DLI_MAX_LEVELS);

    CheckDimensions(dimensions);
    if (generation <= 0)
        BadDirectory();
    ReadPage(index, root, DLI_HIERARCHY, generation, dimensions, DLI_MAX_LEVELS,
             sizeof(*levels), &header, levels);
    if (header.total != header.count || header.first != 0 || BlockNumberIsValid(header.next) ||
        BlockNumberIsValid(header.modelRoot))
        BadDirectory();
    CheckLevels(levels, header.count, root);
    *buffer = (DliBufferRoot) {header.bufferRoot, header.bufferComponent};
    CheckBufferRoot(buffer, root);
    for (int i = 0; i < header.count; i++)
        if (levels[i].component == buffer->component)
            BadDirectory();
    *nlevels = header.count;
    return levels;
}
