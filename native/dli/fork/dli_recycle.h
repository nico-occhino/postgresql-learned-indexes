#ifndef DLI_RECYCLE_H
#define DLI_RECYCLE_H

#include "storage/relfilelocator.h"

#define DLI_RECYCLE_COMPONENT_MIN (INT64CONST(1) << 62)

typedef struct DliRecycleRange
{
    BlockNumber first;
    BlockNumber end;
    int64 component;
    int64 generation;
} DliRecycleRange;

typedef struct DliRetiredBlock
{
    BlockNumber block;
    int64 component;
} DliRetiredBlock;

typedef struct DliRecycle
{
    DliRecycleRange *ranges;
    int count;
    int cursor;
    int64 reserved;
    int64 used;
    int64 bufferUsed;
    DliRetiredBlock *retired;
    int nretired;
    int capacity;
    int64 sourceComponent;
    const DliLevelRoot *active;
    int nactive;
    int64 activeBuffer;
} DliRecycle;

extern int64 DliNewRecycleComponent(void);
extern void DliReservePostingPages(Relation index, int64 generation, int64 wanted, DliRecycle *pool);
extern BlockNumber DliTakePostingPage(DliRecycle *pool, int64 *component, int64 *generation);
extern void DliRememberRetiredPosting(BlockNumber block, void *context);
extern void DliRecordRetiredPostings(Relation index, int64 generation, DliRecycle *pool);
extern void DliRecycleFault(const char *stage);
extern void DliCensusPostingPool(Relation index, int64 generation, DliBlockVisitor eligible,
                                 DliBlockVisitor pending, void *context);

#endif
