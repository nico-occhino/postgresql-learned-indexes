#ifndef DLI_POSTINGS_H
#define DLI_POSTINGS_H

#include "lib/stringinfo.h"

#include "dli_directory.h"
#include "dli_recycle.h"

/* Physical identity of a sealed bucket within a learned component.
 * Different hierarchy generations can reuse the same immutable component. */
typedef struct DliPostingKey
{
    int64 component;
    int32 bucket;
    uint8 model[PG_SHA256_DIGEST_LENGTH];
} DliPostingKey;

typedef struct DliPostingInput
{
    ItemPointerData tid;
    const HalfVector *value;
} DliPostingInput;

typedef void (*DliPostingVisitor)(ItemPointer tid, HalfVector *value, void *context);

extern BlockNumber DliSealPostings(Relation index, const DliPostingKey *key, int dimensions,
                                   const DliPostingInput *input, int count);
extern int64 DliPostingPagesNeeded(int dimensions, int64 count);
extern void DliRememberDrainedBuffer(Relation index, const DliBufferRoot *buffer,
                                     int dimensions, int64 generation, DliRecycle *pool);
extern int64 DliMutablePostingSlots(Relation index, const DliBufferRoot *buffer, int dimensions);
extern BlockNumber DliSealPostingsRecycled(Relation index, const DliPostingKey *key, int dimensions,
                                           const DliPostingInput *input, int count, DliRecycle *pool);
extern int64 DliVisitPostingsCollectPages(Relation index, const DliPostingKey *key, BlockNumber first,
                                         int dimensions, DliPostingVisitor visit,
                                         DliBlockVisitor visitBlock, void *context);

/* Visits live TIDs, returning inspected physical slots, including removals. */
extern int64 DliVisitPostings(Relation index, const DliPostingKey *key, BlockNumber first,
                             int dimensions, DliPostingVisitor visit, void *context);

extern int64 DliVisitTemporalCandidates(Relation index, BlockNumber root, int64 generation, HalfVector *query,
                                  int arity, int64 budget, bool density, bool exhaustive,
                                  DliPostingVisitor visit, void *context, StringInfo selection);

extern BlockNumber DliCreateMutableBuffer(Relation index, int64 component, int dimensions);
extern void DliAppendMutableBuffer(Relation index, BlockNumber root, int64 component, int dimensions,
                                  const DliPostingInput *input);
extern int64 DliVisitMutableBuffer(Relation index, BlockNumber root, int64 component, int dimensions,
                                 DliPostingVisitor visit, void *context);

/* Census variants validate the same pages without decoding vector values. */
extern int64 DliVisitPostingPages(Relation index, const DliPostingKey *key, BlockNumber first,
                                 int dimensions, DliBlockVisitor visit, void *context);
extern int64 DliVisitMutablePages(Relation index, BlockNumber root, int64 component, int dimensions,
                                 DliBlockVisitor visit, void *context);

typedef struct DliPostingPruneStats
{
    int64 slots;
    int64 live;
    int64 removed;
} DliPostingPruneStats;

extern DliPostingPruneStats DliPrunePostings(Relation index, const DliPostingKey *key,
                                            BlockNumber first, int dimensions, const DliLevelRoot *trackedLevel,
                                            IndexBulkDeleteCallback isDead, void *context);
extern DliPostingPruneStats DliPruneMutableBuffer(Relation index, BlockNumber root, int64 component,
                                                 int dimensions, IndexBulkDeleteCallback isDead,
                                                 void *context);

/* The first support function fixes the metric of a temporal index. */
typedef enum DliMetric
{
    DLI_METRIC_COSINE = 0,
    DLI_METRIC_L2,
    DLI_METRIC_IP
} DliMetric;

extern DliMetric DliIndexMetric(Relation index);
extern PGFunction DliScoreFunction(DliMetric metric);
extern HalfVector *DliRouteInput(DliMetric metric, HalfVector *value);

#endif
