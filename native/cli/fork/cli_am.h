#ifndef CLI_AM_H
#define CLI_AM_H

#include "cli_generation.h"

void CliInit(void);
extern int cliSearchBudget;
extern bool cliTraceSearch;
extern bool cliCacheModel;
void CliValidateValue(const HalfVector *value, int dimensions);
CliLoadedGeneration CliReadCurrent(Relation index);
CliLoadedGeneration CliReadServing(Relation index);
void CliSwitchSelector(Relation index, int64 generation, BlockNumber root);
char *CliHeapDigest(Relation heap, AttrNumber attr, Snapshot snapshot, int64 *population);
void CliInitScanCallbacks(IndexAmRoutine *am);

#endif
