#ifndef CLI_POSTINGS_H
#define CLI_POSTINGS_H

#include "access/genam.h"
#include "utils/relcache.h"

typedef struct CliPostingChain
{
    uint64 bucket;                 /* Stable ID, independent of router row ordinal. */
    BlockNumber anchor;            /* Physical chain identity, unique until reclamation. */
} CliPostingChain;

typedef struct CliPostingCounts
{
    uint64 slots;
    uint64 tombstones;
} CliPostingCounts;

typedef void (*CliPostingVisitor)(ItemPointer tid, void *context);

CliPostingChain CliCreatePostingChain(Relation index, uint64 bucket);
void CliAppendPosting(Relation index, CliPostingChain chain, ItemPointer tid);
CliPostingCounts CliVisitPostings(Relation index, CliPostingChain chain,
                                 CliPostingVisitor visit, void *context);
CliPostingCounts CliPrunePostings(Relation index, CliPostingChain chain,
                                  IndexBulkDeleteCallback isDead, void *context);

#endif
