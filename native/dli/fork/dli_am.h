#ifndef DLI_AM_H
#define DLI_AM_H

extern IndexBuildResult *DliBuild(Relation heap, Relation index, IndexInfo *indexInfo);
extern void DliBuildEmpty(Relation index);
extern bool DliInsert(Relation index, Datum *values, bool *isnull, ItemPointer tid,
                      Relation heap, IndexUniqueCheck unique, bool unchanged, IndexInfo *indexInfo);
extern IndexBulkDeleteResult *DliBulkDelete(IndexVacuumInfo *info, IndexBulkDeleteResult *stats,
                                            IndexBulkDeleteCallback callback, void *context);
extern IndexBulkDeleteResult *DliVacuumCleanup(IndexVacuumInfo *info, IndexBulkDeleteResult *stats);
extern int DliServingDimensions(Relation index);
extern bool dli_temporal_trace_buckets;

extern int64 DliVisitServingCandidates(Relation index, HalfVector *query, DliPostingVisitor visit, void *context);

#endif
