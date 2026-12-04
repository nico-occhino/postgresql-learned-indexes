/*
 * Research-only backend-local counter for explicit executor-side distance
 * calls. The harness must reset it before each request and must use one
 * connection per in-flight request. It does not instrument implicit index
 * support functions or ordinary operators.
 */
#include "postgres.h"
#include "fmgr.h"
#include "catalog/pg_proc_d.h"
#include "catalog/pg_type_d.h"
#include "miscadmin.h"
#include "utils/acl.h"
#include "utils/lsyscache.h"

PG_MODULE_MAGIC;

static uint64 task43_executor_calls = 0;

PG_FUNCTION_INFO_V1(task43_counter_reset);
Datum
task43_counter_reset(PG_FUNCTION_ARGS)
{
	task43_executor_calls = 0;
	PG_RETURN_VOID();
}

PG_FUNCTION_INFO_V1(task43_counter_read);
Datum
task43_counter_read(PG_FUNCTION_ARGS)
{
	/* Increment refuses values outside int64, so this conversion is safe. */
	PG_RETURN_INT64((int64) task43_executor_calls);
}

PG_FUNCTION_INFO_V1(task43_counted_distance);
Datum
task43_counted_distance(PG_FUNCTION_ARGS)
{
	Oid			function_oid = PG_GETARG_OID(2);
	Oid		   *argument_types;
	Oid			return_type;
	int			nargs;

	/* Never dispatch arbitrary binary-incompatible or unprivileged functions. */
	return_type = get_func_signature(function_oid, &argument_types, &nargs);
	if (nargs != 2 || return_type != FLOAT8OID ||
		argument_types[0] != get_fn_expr_argtype(fcinfo->flinfo, 0) ||
		argument_types[1] != get_fn_expr_argtype(fcinfo->flinfo, 1))
		ereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
						errmsg("distance function has an incompatible signature")));
	pfree(argument_types);
	if (object_aclcheck(ProcedureRelationId, function_oid, GetUserId(), ACL_EXECUTE) != ACLCHECK_OK)
		ereport(ERROR, (errcode(ERRCODE_INSUFFICIENT_PRIVILEGE),
						errmsg("permission denied for distance function")));

	if (task43_executor_calls >= PG_INT64_MAX)
		elog(ERROR, "Task 4.3 executor counter overflow");
	task43_executor_calls++;

	/* Delegate to the explicitly supplied pgvector distance function. */
	return OidFunctionCall2Coll(function_oid, PG_GET_COLLATION(),
								PG_GETARG_DATUM(0), PG_GETARG_DATUM(1));
}
