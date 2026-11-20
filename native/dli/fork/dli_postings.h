#ifndef DLI_POSTINGS_H
#define DLI_POSTINGS_H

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
extern int64 DliVisitPostings(Relation index, const DliPostingKey *key, BlockNumber first,
                             int dimensions, DliPostingVisitor visit, void *context);

#endif
