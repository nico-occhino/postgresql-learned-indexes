#include "postgres.h"
#include "access/relation.h"
#include "catalog/pg_type_d.h"
#include "fmgr.h"
#include "miscadmin.h"
#include "storage/bufmgr.h"
#include "utils/array.h"
#include "utils/timestamp.h"
#include "utils/wait_event.h"

PG_MODULE_MAGIC;
PG_FUNCTION_INFO_V1(hold_heap_audit_pins);

Datum
hold_heap_audit_pins(PG_FUNCTION_ARGS)
{
    Relation heap = relation_open(PG_GETARG_OID(0), AccessShareLock);
    ArrayType *blocks = PG_GETARG_ARRAYTYPE_P(1);
    Datum *items;
    int count;
    Buffer *pins;
    TimestampTz started;

    deconstruct_array(blocks, INT8OID, 8, FLOAT8PASSBYVAL, TYPALIGN_DOUBLE,
                      &items, NULL, &count);
    pins = palloc_array(Buffer, count);
    for (int i = 0; i < count; i++)
        pins[i] = ReadBuffer(heap, DatumGetInt64(items[i]));
    started = GetCurrentTimestamp();
    pgstat_report_wait_start(PG_WAIT_EXTENSION);
    while (!TimestampDifferenceExceeds(started, GetCurrentTimestamp(), 30000))
    {
        CHECK_FOR_INTERRUPTS();
        pg_usleep(20000);
    }
    pgstat_report_wait_end();
    for (int i = 0; i < count; i++)
        ReleaseBuffer(pins[i]);
    relation_close(heap, AccessShareLock);
    PG_RETURN_VOID();
}
