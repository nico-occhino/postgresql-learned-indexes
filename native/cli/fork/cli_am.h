#ifndef CLI_AM_H
#define CLI_AM_H

#include "cli_generation.h"

void CliInit(void);
extern int cliSearchBudget;
extern bool cliTraceSearch;
void CliValidateValue(const HalfVector *value, int dimensions);
CliLoadedGeneration CliReadCurrent(Relation index);
void CliInitScanCallbacks(IndexAmRoutine *am);

#endif
