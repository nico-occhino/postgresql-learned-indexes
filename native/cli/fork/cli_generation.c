/* Immutable metadata and router pages for the native flat CLI index. */
#include "postgres.h"

#include "access/generic_xlog.h"
#include "miscadmin.h"
#include "port/pg_crc32c.h"
#include "storage/bufmgr.h"
#include "utils/rel.h"

#include "ivfflat.h"
#include "lmi_router.h"
#include "cli_generation.h"

#define CLI_GENERATION_MAGIC 0x434c4947
#define CLI_GENERATION_VERSION 1
#define CLI_PAGE_START MAXALIGN(SizeOfPageHeaderData)

typedef enum CliPageKind
{
    CLI_META = 1,
    CLI_MANIFEST,
    CLI_DIRECTORY,
    CLI_MODEL
} CliPageKind;

typedef struct CliBlobPage
{
    uint32 magic;
    uint16 version;
    uint16 kind;
    Oid owner;
    RelFileLocator locator;
    BlockNumber self;
    BlockNumber next;
    int64 generation;
    uint32 offset;
    uint32 bytes;
    uint32 total;
    pg_crc32c checksum;
} CliBlobPage;

typedef struct CliManifest
{
    CliGeneration state;
    BlockNumber directory;
    BlockNumber modelRoot;
    uint32 modelBytes;
    unsigned char digest[PG_SHA256_DIGEST_LENGTH];
} CliManifest;

#define CLI_BLOB_CAPACITY (BLCKSZ - CLI_PAGE_START - sizeof(CliBlobPage))

static void
Corrupt(void)
{
    ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED),
                    errmsg("invalid CLI generation metadata")));
}

static pg_crc32c
Checksum(const CliBlobPage *header, const char *payload)
{
    pg_crc32c crc;

    INIT_CRC32C(crc);
    COMP_CRC32C(crc, header, offsetof(CliBlobPage, checksum));
    COMP_CRC32C(crc, payload, header->bytes);
    FIN_CRC32C(crc);
    return crc;
}

static BlockNumber
WriteChunk(Relation index, CliPageKind kind, int64 generation, BlockNumber next,
           const char *input, uint32 offset, uint32 bytes, uint32 total)
{
    CliBlobPage header;
    Buffer buffer;
    GenericXLogState *wal;
    Page page;
    char *payload;

    buffer = IvfflatNewBuffer(index, MAIN_FORKNUM);
    memset(&header, 0, sizeof(header));
    header.magic = CLI_GENERATION_MAGIC;
    header.version = CLI_GENERATION_VERSION;
    header.kind = kind;
    header.owner = RelationGetRelid(index);
    header.locator = index->rd_locator;
    header.self = BufferGetBlockNumber(buffer);
    header.next = next;
    header.generation = generation;
    header.offset = offset;
    header.bytes = bytes;
    header.total = total;
    header.checksum = Checksum(&header, input + offset);

    wal = GenericXLogStart(index);
    page = GenericXLogRegisterBuffer(wal, buffer, GENERIC_XLOG_FULL_IMAGE);
    PageInit(page, BLCKSZ, 0);
    payload = PageGetContents(page);
    memcpy(payload, &header, sizeof(header));
    memcpy(payload + sizeof(header), input + offset, bytes);
    ((PageHeader) page)->pd_lower = CLI_PAGE_START + sizeof(header) + bytes;
    GenericXLogFinish(wal);
    UnlockReleaseBuffer(buffer);
    return header.self;
}

static BlockNumber
WriteBlob(Relation index, CliPageKind kind, int64 generation, const void *input, uint32 total)
{
    BlockNumber next = InvalidBlockNumber;
    uint32 end = total;

    if (index->rd_rel->relpersistence != RELPERSISTENCE_PERMANENT || !RelationNeedsWAL(index))
        ereport(ERROR, (errcode(ERRCODE_FEATURE_NOT_SUPPORTED),
                        errmsg("CLI requires a WAL-logged index")));
    Assert(total > 0);
    /* Tail first keeps every next pointer below its own physical block. */
    while (end > 0)
    {
        uint32 bytes = Min(end, CLI_BLOB_CAPACITY);
        uint32 offset = end - bytes;

        CHECK_FOR_INTERRUPTS();
        next = WriteChunk(index, kind, generation, next, input, offset, bytes, total);
        end = offset;
    }
    return next;
}

static void
ReadBlob(Relation index, CliPageKind kind, int64 generation, BlockNumber block,
         void *output, uint32 total)
{
    BlockNumber blocks = RelationGetNumberOfBlocks(index);
    uint32 offset = 0;

    do
    {
        Buffer buffer;
        Page page;
        PageHeader bounds;
        CliBlobPage header;
        const char *payload;

        CHECK_FOR_INTERRUPTS();
        if (!BlockNumberIsValid(block) || block >= blocks || (block == 0) != (kind == CLI_META))
            Corrupt();
        buffer = ReadBuffer(index, block);
        LockBuffer(buffer, BUFFER_LOCK_SHARE);
        page = BufferGetPage(buffer);
        bounds = (PageHeader) page;
        if (PageIsNew(page) || bounds->pd_lower < CLI_PAGE_START + sizeof(header) ||
            bounds->pd_lower > BLCKSZ || bounds->pd_upper != BLCKSZ ||
            bounds->pd_special != BLCKSZ)
            Corrupt();
        payload = PageGetContents(page);
        memcpy(&header, payload, sizeof(header));
        payload += sizeof(header);
        if (header.magic != CLI_GENERATION_MAGIC || header.version != CLI_GENERATION_VERSION ||
            header.kind != kind || header.owner != RelationGetRelid(index) ||
            !RelFileLocatorEquals(header.locator, index->rd_locator) || header.self != block ||
            header.generation != generation || header.offset != offset || header.total != total ||
            header.bytes == 0 || header.bytes > total - offset ||
            header.bytes != bounds->pd_lower - CLI_PAGE_START - sizeof(header) ||
            (BlockNumberIsValid(header.next) && (header.next == 0 || header.next >= block)) ||
            !EQ_CRC32C(header.checksum, Checksum(&header, payload)))
            Corrupt();
        memcpy((char *) output + offset, payload, header.bytes);
        UnlockReleaseBuffer(buffer);
        offset += header.bytes;
        block = header.next;
    } while (BlockNumberIsValid(block));

    if (offset != total)
        Corrupt();
}

static void
CheckDimensions(int dimensions)
{
    if (dimensions < 1 || dimensions > IVFFLAT_MAX_DIM)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                        errmsg("CLI requires a fixed halfvec dimension up to %d", IVFFLAT_MAX_DIM)));
}

void
CliInitMetapage(Relation index, int dimensions)
{
    CheckDimensions(dimensions);
    if (RelationGetNumberOfBlocks(index) != 0 ||
        WriteBlob(index, CLI_META, 0, &dimensions, sizeof(dimensions)) != 0)
        elog(ERROR, "CLI expected an empty index before creating its metapage");
}

int
CliReadMetapage(Relation index)
{
    int dimensions;

    ReadBlob(index, CLI_META, 0, 0, &dimensions, sizeof(dimensions));
    if (dimensions < 1 || dimensions > IVFFLAT_MAX_DIM)
        Corrupt();
    return dimensions;
}

static void
CheckState(const CliGeneration *state)
{
    if (state->generation < 1 || state->buckets < 1 || state->buckets > IVFFLAT_MAX_LISTS ||
        state->bucketsLast < 1 || state->bucketsLast > IVFFLAT_MAX_LISTS ||
        state->bucketMax < 1 || state->nextBucket < 1 ||
        !isfinite(state->initialEntropy) || state->initialEntropy < 0)
        Corrupt();
}

static int
BlockCompare(const void *a, const void *b)
{
    BlockNumber left = *(const BlockNumber *) a;
    BlockNumber right = *(const BlockNumber *) b;

    return (left > right) - (left < right);
}

static void
CheckDirectory(const CliGeneration *state, const CliPostingChain *chains, BlockNumber limit)
{
    BlockNumber *anchors = palloc_array(BlockNumber, state->buckets);

    for (int i = 0; i < state->buckets; i++)
    {
        /* Allocated IDs are monotonic. Removing a bucket keeps survivor
         * order, so this also proves that every output ID occurs once. */
        if (chains[i].bucket >= (uint64) state->nextBucket ||
            (i > 0 && chains[i - 1].bucket >= chains[i].bucket) ||
            chains[i].anchor == 0 || chains[i].anchor >= limit)
            Corrupt();
        anchors[i] = chains[i].anchor;
    }
    qsort(anchors, state->buckets, sizeof(*anchors), BlockCompare);
    for (int i = 1; i < state->buckets; i++)
        if (anchors[i - 1] == anchors[i])
            Corrupt();
    pfree(anchors);
}

/* CLC1 uses the same 16-byte little-endian header shape as LMI1,
 * with hidden=0 and one Float32 unit centroid per output row. */
LmiModel *
CliDecodeModel(unsigned char *raw, Size bytes, int dimensions, int buckets)
{
    LmiModel *model;
    pg_cryptohash_ctx *sha;
    int failed;
    Size count;

    if (bytes < 4 || memcmp(raw, "CLC1", 4) != 0)
        return LmiDecode(raw, bytes, dimensions, buckets);
    if (dimensions < 1 || dimensions > IVFFLAT_MAX_DIM ||
        buckets < 1 || buckets > IVFFLAT_MAX_LISTS || bytes < 16 || bytes > LMI_MAX_BYTES ||
        LmiReadU32(raw + 4) != dimensions || LmiReadU32(raw + 8) != 0 ||
        LmiReadU32(raw + 12) != buckets)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("invalid CLC1 model header")));
    count = (Size) dimensions * buckets;
    if (bytes != 16 + count * sizeof(float))
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("invalid CLC1 centroid length")));
    model = palloc0(offsetof(LmiModel, weights) + (count + LmiBlockedFloats(buckets, dimensions)) * sizeof(float));
    model->floats = count + LmiBlockedFloats(buckets, dimensions);
    model->block2 = count;
    model->dims = dimensions;
    model->buckets = buckets;
    model->bytes = bytes;
    model->raw = raw;
    for (int b = 0; b < buckets; b++)
    {
        double norm = 0;
        for (int d = 0; d < dimensions; d++)
        {
            Size i = (Size) b * dimensions + d;
            uint32 bits = LmiReadU32(raw + 16 + i * 4);
            float weight;

            memcpy(&weight, &bits, sizeof(weight));
            if (!isfinite(weight))
                ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("nonfinite CLC1 centroid")));
            model->weights[i] = weight;
            norm += (double) weight * weight;
        }
        if (fabs(norm - 1.0) > 1e-5)
            ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE), errmsg("CLC1 centroid is not unit length")));
    }
    LmiBlockLayer(model->weights + model->block2, model->weights, NULL, buckets, dimensions);
    sha = pg_cryptohash_create(PG_SHA256);
    failed = pg_cryptohash_init(sha) || pg_cryptohash_update(sha, raw, bytes) ||
        pg_cryptohash_final(sha, model->digest, sizeof(model->digest));
    pg_cryptohash_free(sha);
    if (failed)
        elog(ERROR, "could not hash CLC1 model");
    return model;
}

BlockNumber
CliStoreGeneration(Relation index, const CliGeneration *state, const CliPostingChain *chains,
                   unsigned char *model, Size modelBytes)
{
    CliManifest manifest;
    LmiModel *decoded;
    CliPostingChain *directory;

    if (CliReadMetapage(index) != state->dimensions)
        Corrupt();
    CheckState(state);
    CheckDirectory(state, chains, RelationGetNumberOfBlocks(index));
    decoded = CliDecodeModel(model, modelBytes, state->dimensions, state->buckets);
    memset(&manifest, 0, sizeof(manifest));
    manifest.state.generation = state->generation;
    manifest.state.dimensions = state->dimensions;
    manifest.state.buckets = state->buckets;
    manifest.state.bucketMax = state->bucketMax;
    manifest.state.bucketsLast = state->bucketsLast;
    manifest.state.nextBucket = state->nextBucket;
    manifest.state.initialEntropy = state->initialEntropy;
    manifest.state.imbalance = state->imbalance;
    manifest.modelBytes = decoded->bytes;
    memcpy(manifest.digest, decoded->digest, sizeof(manifest.digest));
    pfree(decoded);

    /* Serialize explicit fields into zeroed structs, including padding. */
    directory = palloc0_array(CliPostingChain, state->buckets);
    for (int i = 0; i < state->buckets; i++)
    {
        directory[i].bucket = chains[i].bucket;
        directory[i].anchor = chains[i].anchor;
    }
    manifest.directory = WriteBlob(index, CLI_DIRECTORY, state->generation, directory,
                                   state->buckets * sizeof(*directory));
    manifest.modelRoot = WriteBlob(index, CLI_MODEL, state->generation, model, modelBytes);
    pfree(directory);
    return WriteBlob(index, CLI_MANIFEST, state->generation, &manifest, sizeof(manifest));
}

CliLoadedGeneration
CliLoadGeneration(Relation index, int64 generation, BlockNumber root)
{
    CliLoadedGeneration loaded;
    CliManifest manifest;
    unsigned char *raw;

    ReadBlob(index, CLI_MANIFEST, generation, root, &manifest, sizeof(manifest));
    CheckState(&manifest.state);
    if (manifest.state.generation != generation ||
        manifest.state.dimensions != CliReadMetapage(index) || manifest.modelBytes < 16 ||
        manifest.modelBytes > LMI_MAX_BYTES || manifest.modelRoot >= root || manifest.directory >= root)
        Corrupt();

    loaded.state = manifest.state;
    loaded.chains = palloc_array(CliPostingChain, loaded.state.buckets);
    ReadBlob(index, CLI_DIRECTORY, generation, manifest.directory, loaded.chains,
             loaded.state.buckets * sizeof(*loaded.chains));
    CheckDirectory(&loaded.state, loaded.chains, manifest.directory);
    raw = palloc(manifest.modelBytes);
    ReadBlob(index, CLI_MODEL, generation, manifest.modelRoot, raw, manifest.modelBytes);
    loaded.model = CliDecodeModel(raw, manifest.modelBytes, loaded.state.dimensions, loaded.state.buckets);
    if (memcmp(loaded.model->digest, manifest.digest, sizeof(manifest.digest)) != 0)
        Corrupt();
    loaded.model->half_input = true;
    return loaded;
}
