#ifndef DLI_TEMPORAL_ROUTE_H
#define DLI_TEMPORAL_ROUTE_H

/* One row per learned bucket, grouped by strictly increasing 1-based level.
 * Include zero-occupancy buckets: the softmax denominator includes their logits.
 * The separate mutable buffer is represented in output by ordinal zero. */
typedef struct DliRouteBucket
{
    int level;
    int ordinal;
    int64 entries;
    double score;
} DliRouteBucket;

typedef struct DliRoutePlan
{
    DliRouteBucket *buckets;
    int count;
    int64 entries;
} DliRoutePlan;

extern DliRoutePlan DliRouteSelect(const DliRouteBucket *input, int count, int arity,
                                  int64 bufferEntries, int64 budget, bool density, bool exhaustive,
                                  const int64 *liveByLevel);

#endif
