/* Cross-level selection for the temporal DLI access method. */
#include "postgres.h"

#include <limits.h>
#include <math.h>

#include "catalog/pg_type_d.h"
#include "common/int.h"
#include "common/sha2.h"
#include "fmgr.h"
#include "utils/array.h"
#include "utils/lsyscache.h"
#include "vector.h"

#include "ivfflat.h"
#include "lmi_router.h"
#include "dli_temporal_route.h"
#include "dli_directory.h"

static int
CompareBuckets(const void *a, const void *b)
{
    const DliRouteBucket *left = a;
    const DliRouteBucket *right = b;

    if (left->score != right->score)
        return left->score > right->score ? -1 : 1;
    if (left->level != right->level)
        return left->level < right->level ? -1 : 1;
    return (left->ordinal > right->ordinal) - (left->ordinal < right->ordinal);
}

static int64
AddEntries(int64 left, int64 right)
{
    if (right < 0 || left > PG_INT64_MAX - right)
        ereport(ERROR, (errcode(ERRCODE_NUMERIC_VALUE_OUT_OF_RANGE),
                        errmsg("invalid DLI candidate population")));
    return left + right;
}

DliRoutePlan
DliRouteSelect(const DliRouteBucket *input, int count, int arity,
               int64 bufferEntries, int64 budget, bool density, bool exhaustive,
               const int64 *liveByLevel)
{
    DliRoutePlan result = {0};
    int inserted = 0;
    int64 learnedLive = 0;
    int previousLevel = 0;

    if (arity < 2 || budget <= 0 || bufferEntries < 0 || count < 0 || count == INT_MAX)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                        errmsg("invalid DLI route configuration")));

    result.buckets = palloc_array(DliRouteBucket, count + 1);
    if (bufferEntries > 0)
        result.buckets[inserted++] = (DliRouteBucket) {0, 0, bufferEntries, 1.0};
    if (liveByLevel != NULL)
    {
        for (int i = 0; i < DLI_MAX_LEVELS; i++)
            learnedLive = AddEntries(learnedLive, liveByLevel[i]);
        /* Only learned levels share the quota. Buffer cost is additional. */
        result.count = inserted;
        result.entries = bufferEntries;
    }

    for (int first = 0; first < count;)
    {
        int level = input[first].level;
        int stop = first;
        int begin = inserted;
        double maximum = -INFINITY;
        double total = 0.0;
        double scale = 1.0;
        int64 population = 0;

        if (level <= previousLevel || level > DLI_MAX_LEVELS)
            ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                            errmsg("DLI buckets are not grouped by increasing learned level")));
        previousLevel = level;
        while (stop < count && input[stop].level == level)
        {
            const DliRouteBucket *bucket = &input[stop++];

            if (!isfinite(bucket->score))
                ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                                errmsg("non-finite DLI bucket logit")));
            population = AddEntries(population, bucket->entries);
            maximum = Max(maximum, bucket->score);
        }
        if (population > 0)
        {
            /* The source code uses its zero-based list index. Doing the
             * softmax per level also preserves empty classes in its denominator. */
            if (!density && liveByLevel == NULL)
                scale = pow((double) arity, level - 1);
            if (!isfinite(scale))
                ereport(ERROR, (errcode(ERRCODE_NUMERIC_VALUE_OUT_OF_RANGE),
                                errmsg("DLI route normalization overflow")));
            for (int i = first; i < stop; i++)
                total += exp(input[i].score - maximum);
            for (int i = first; i < stop; i++)
            {
                DliRouteBucket bucket = input[i];
                double probability;

                if (bucket.entries == 0)
                    continue;
                probability = exp(bucket.score - maximum) / total;
                bucket.score = density ?
                    probability * ((double) population / bucket.entries) :
                    probability * scale;
                result.buckets[inserted++] = bucket;
            }
        }
        if (liveByLevel != NULL)
        {
            int64 live = liveByLevel[level - 1];
            int64 quota = 1;
            int64 bought = 0;

            if (live > population)
                ereport(ERROR, (errcode(ERRCODE_INDEX_CORRUPTED),
                                errmsg("DLI live population exceeds physical slots")));
            if (learnedLive > 0)
            {
                int64 product;

                /* Native GUC is bounded by INT_MAX and each level by
                 * buffer capacity times the native router bucket limit. */
                if (pg_mul_s64_overflow(budget, live, &product))
                    ereport(ERROR, (errcode(ERRCODE_NUMERIC_VALUE_OUT_OF_RANGE),
                                    errmsg("DLI proportional quota overflow")));
                quota = Max(1, product / learnedLive);
            }
            qsort(result.buckets + begin, inserted - begin, sizeof(*result.buckets), CompareBuckets);
            while (result.count < inserted && (exhaustive || bought < quota))
                bought = AddEntries(bought, result.buckets[result.count++].entries);
            result.entries = AddEntries(result.entries, bought);
            inserted = result.count;
        }
        first = stop;
    }

    if (liveByLevel != NULL)
        return result;

    qsort(result.buckets, inserted, sizeof(*result.buckets), CompareBuckets);
    while (result.count < inserted && (exhaustive || result.entries < budget))
    {
        result.entries = AddEntries(result.entries, result.buckets[result.count].entries);
        result.count++;
    }
    return result;
}

static void
ReadArray(ArrayType *array, Oid type, Datum **items, int *count)
{
    int16 length;
    bool byValue;
    char alignment;

    get_typlenbyvalalign(type, &length, &byValue, &alignment);
    deconstruct_array(array, type, length, byValue, alignment, items, NULL, count);
}

/* Scratch-cluster diagnostics exercise the backend kernel with deterministic
 * supplied logits. These SQL bindings are outside the installed extension. */
FUNCTION_PREFIX PG_FUNCTION_INFO_V1(dli_temporal_preview);
Datum
dli_temporal_preview(PG_FUNCTION_ARGS)
{
    ArrayType *levels = PG_GETARG_ARRAYTYPE_P(3);
    ArrayType *logits = PG_GETARG_ARRAYTYPE_P(4);
    ArrayType *sizes = PG_GETARG_ARRAYTYPE_P(5);
    Datum *levelItems;
    Datum *logitItems;
    Datum *sizeItems;
    Datum *selected;
    DliRouteBucket *buckets;
    int nlevels, nlogits, nsizes;
    DliRoutePlan plan;

    if (ARR_NDIM(levels) > 1 || ARR_NDIM(logits) > 1 || ARR_NDIM(sizes) > 1 ||
        array_contains_nulls(levels) || array_contains_nulls(logits) || array_contains_nulls(sizes))
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                        errmsg("DLI route arrays must be one-dimensional and contain no nulls")));
    ReadArray(levels, INT4OID, &levelItems, &nlevels);
    ReadArray(logits, FLOAT8OID, &logitItems, &nlogits);
    ReadArray(sizes, INT8OID, &sizeItems, &nsizes);
    if (nlevels != nlogits || nlevels != nsizes)
        ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
                        errmsg("DLI route arrays have different lengths")));

    buckets = palloc_array(DliRouteBucket, nlevels);
    for (int i = 0; i < nlevels; i++)
    {
        buckets[i].level = DatumGetInt32(levelItems[i]);
        buckets[i].ordinal = i + 1;
        buckets[i].entries = DatumGetInt64(sizeItems[i]);
        buckets[i].score = DatumGetFloat8(logitItems[i]);
    }
    plan = DliRouteSelect(buckets, nlevels, PG_GETARG_INT32(0), PG_GETARG_INT64(2),
                          PG_GETARG_INT64(1), PG_GETARG_BOOL(6), PG_GETARG_BOOL(7), NULL);
    selected = palloc_array(Datum, plan.count);
    for (int i = 0; i < plan.count; i++)
        selected[i] = Int32GetDatum(plan.buckets[i].ordinal);
    PG_RETURN_ARRAYTYPE_P(construct_array_builtin(selected, plan.count, INT4OID));
}
