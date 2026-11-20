/*
 * Stage 1: establish a distinct native AM with a single exhaustive list.
 * pgvector owns the on-disk tuples and the scan/insert/vacuum callbacks.
 * This file deliberately contains no learned model or learned routing.
 */
#include "postgres.h"

#include "access/amapi.h"
#include "access/reloptions.h"
#include "commands/defrem.h"
#include "fmgr.h"
#include "nodes/execnodes.h"
#include "utils/rel.h"

#if PG_VERSION_NUM < 180000 || PG_VERSION_NUM >= 190000
#error "This scaffold is pinned to PostgreSQL major version 18"
#endif

PG_MODULE_MAGIC;
PG_FUNCTION_INFO_V1(lmi_handler);

static amoptions_function ivf_options;
static ambuild_function ivf_build;
static ambuildempty_function ivf_build_empty;

static bytea *
lmi_options(Datum options, bool validate)
{
    List *items = untransformRelOptions(options);

    /* Use pgvector's own parser for the binary rd_options layout. Explicit
     * lists=1 is mandatory so a missing reloptions field cannot silently
     * make pgvector use its usual multi-list default. */
    if (list_length(items) != 1 ||
        strcmp(((DefElem *) linitial(items))->defname, "lists") != 0 ||
        strcmp(defGetString((DefElem *) linitial(items)), "1") != 0)
        ereport(ERROR,
                (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                 errmsg("lmi requires WITH (lists = 1) in this stage")));

    return ivf_options(options, validate);
}

static IndexBuildResult *
lmi_build(Relation heap, Relation index, IndexInfo *info)
{
    if (index->rd_options == NULL)
        ereport(ERROR,
                (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                 errmsg("lmi requires WITH (lists = 1) in this stage")));

    /* Start with the regular logged build path. Concurrent build is a
     * separate lifecycle gate and may leave an invalid catalog entry. */
    if (info->ii_Concurrent ||
        index->rd_rel->relpersistence != RELPERSISTENCE_PERMANENT)
        ereport(ERROR,
                (errcode(ERRCODE_FEATURE_NOT_SUPPORTED),
                 errmsg("lmi currently requires a regular build on a logged table")));

    return ivf_build(heap, index, info);
}

static void
lmi_build_empty(Relation index)
{
    if (index->rd_options == NULL)
        ereport(ERROR,
                (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                 errmsg("lmi requires WITH (lists = 1) in this stage")));

    ivf_build_empty(index);
}

Datum
lmi_handler(PG_FUNCTION_ARGS)
{
    PGFunction handler;
    IndexAmRoutine *ivf;
    IndexAmRoutine *lmi;

    /* The handler symbol is a private implementation dependency pinned by
     * the SQL install check. Reuse its callbacks without importing any
     * private pgvector C structs or changing the upstream AM registration. */
    handler = (PGFunction) load_external_function("$libdir/vector", "ivfflathandler", true, NULL);
    ivf = (IndexAmRoutine *) DatumGetPointer(DirectFunctionCall1(handler, PG_GETARG_DATUM(0)));
    lmi = makeNode(IndexAmRoutine);
    *lmi = *ivf;
    pfree(ivf);
    ivf_options = lmi->amoptions;
    ivf_build = lmi->ambuild;
    ivf_build_empty = lmi->ambuildempty;

    lmi->amoptions = lmi_options;
    lmi->ambuild = lmi_build;
    lmi->ambuildempty = lmi_build_empty;
    lmi->amcanbuildparallel = false;
    lmi->amparallelvacuumoptions = 0;

    PG_RETURN_POINTER(lmi);
}
