#ifndef CLI_GENERATION_H
#define CLI_GENERATION_H

#include "cli_postings.h"

/* Generations are immutable. The selector identifies the only current root;
 * the index metapage validates layout and physical identity. */
typedef struct CliGeneration
{
    int64 generation;
    int32 dimensions;
    int32 buckets;
    int32 bucketMax;
    int32 bucketsLast;
    int64 nextBucket;
    float8 initialEntropy;
    bool imbalance;
} CliGeneration;

typedef struct CliLoadedGeneration
{
    CliGeneration state;
    CliPostingChain *chains;       /* Output ordinal -> stable ID and anchor */
    struct LmiModel *model;
} CliLoadedGeneration;

struct LmiModel *CliDecodeModel(unsigned char *raw, Size bytes, int dimensions, int buckets);
void CliInitMetapage(Relation index, int dimensions);
int CliReadMetapage(Relation index);
BlockNumber CliStoreGeneration(Relation index, const CliGeneration *state,
                               const CliPostingChain *chains, unsigned char *model,
                               Size modelBytes);
CliLoadedGeneration CliLoadGeneration(Relation index, int64 generation, BlockNumber root);

#endif
