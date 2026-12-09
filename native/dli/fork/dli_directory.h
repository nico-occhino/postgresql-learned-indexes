#ifndef DLI_DIRECTORY_H
#define DLI_DIRECTORY_H

#include "access/generic_xlog.h"

#define DLI_HIERARCHY 1
#define DLI_LEVEL_DIRECTORY 2
#define DLI_LEVEL_MODEL 3

/* Each successive geometric level at least doubles the capacity, so 63
 * levels can represent any positive int64 population. */
#define DLI_MAX_LEVELS 63

/* Block zero and component zero together mean an absent buffer. */
typedef struct DliBufferRoot
{
    BlockNumber root;
    int64 component;
} DliBufferRoot;

typedef struct DliBucketRoot
{
    BlockNumber root;
    int64 rows;
} DliBucketRoot;

typedef struct DliLevelRoot
{
    int64 component;
    int64 modelComponent;
    int64 rows;
    BlockNumber directory;
    BlockNumber modelRoot;
    int32 position;
    int32 buckets;
    uint8 modelDigest[PG_SHA256_DIGEST_LENGTH];
} DliLevelRoot;

typedef void (*DliBlockVisitor)(BlockNumber block, void *context);

extern bool DliReadRetiredMetadataImage(Relation index, Page page, BlockNumber block,
                                        int kind, int64 identity, int dimensions);
extern LmiModel *DliReadLevelModelWithPages(Relation index, int dimensions, const DliLevelRoot *level,
                                           DliBlockVisitor visit, void *context);
extern DliBucketRoot *DliReadLevelDirectoryWithPages(Relation index, int dimensions, const DliLevelRoot *level,
                                                    DliBlockVisitor visit, void *context);

extern BlockNumber DliWriteLevelModel(Relation index, int dimensions, DliLevelRoot *level,
                                      unsigned char *raw, Size bytes);
extern LmiModel *DliReadLevelModel(Relation index, int dimensions, const DliLevelRoot *level);
extern int DliEstimateRouterIO(Relation index, int dimensions, const DliLevelRoot *level,
                               int *modelBytes);
extern BlockNumber DliWriteLevelDirectory(Relation index, int dimensions,
                                          const DliLevelRoot *level, const DliBucketRoot *buckets);
extern DliBucketRoot *DliReadLevelDirectory(Relation index, int dimensions, const DliLevelRoot *level);
extern DliBucketRoot *DliReadTrackedLevelDirectory(Relation index, int dimensions,
                                                      const DliLevelRoot *level, int64 *live);
extern Buffer DliDecrementLevelPopulation(Relation index, int dimensions, const DliLevelRoot *level,
                                          int removed, GenericXLogState *wal);
extern BlockNumber DliWriteHierarchy(Relation index, int64 generation, int dimensions,
                                    const DliLevelRoot *levels, int nlevels, const DliBufferRoot *buffer);
extern DliLevelRoot *DliReadHierarchy(Relation index, BlockNumber root, int64 generation,
                                     int dimensions, int *nlevels, DliBufferRoot *buffer);

#endif
