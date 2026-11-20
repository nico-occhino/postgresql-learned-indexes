"""Apply a narrowly scoped research overlay to a clean, pinned pgvector tree."""
from pathlib import Path
import shutil
import sys

src = Path(sys.argv[1]) / "src"


def edit(name, *changes):
    path = src / name
    original = text = path.read_text()
    for old, new in changes:
        if text.count(old) != 1:
            raise ValueError(f"{name}: expected a unique anchor {old!r}")
        text = text.replace(old, new)
    if original == text:
        raise ValueError(f"{name}: no changes")
    path.write_text(text)


shutil.copyfile(Path(__file__).with_name("lmi_router.h"), src / "lmi_router.h")
dli_fork = Path(__file__).resolve().parents[2] / "dli" / "fork"
for name in ("dli_temporal_route.c", "dli_temporal_route.h", "dli_generation.c",
             "dli_postings.c", "dli_postings.h", "dli_directory.c", "dli_directory.h"):
    shutil.copyfile(dli_fork / name, src / name)
edit("ivfflat.h",
     ("}			IvfflatOptions;", "	int model_offset;	/* learned AM only */\n	int digest_offset;\n}			IvfflatOptions;"),
     ("typedef struct IvfflatBuildState\n{", "struct LmiModel;\n\ntypedef struct IvfflatBuildState\n{\n	struct LmiModel *lmiModel;"))

edit("ivfflat.c",
     ('#include "vector.h"', '#include "vector.h"\n#include "lmi_router.h"\n#include "utils/array.h"\n\nint lmi_probes;\nbool lmi_trace;\nbool lmi_profile;\nbool lmi_cache_model;\nstatic relopt_kind lmi_relopt_kind;'),
     ('	MarkGUCPrefixReserved("ivfflat");', '''	MarkGUCPrefixReserved("ivfflat");
	lmi_relopt_kind = add_reloption_kind();
	add_int_reloption(lmi_relopt_kind, "lists", "Number of learned buckets",
					  1, 1, IVFFLAT_MAX_LISTS, AccessExclusiveLock);
	add_string_reloption(lmi_relopt_kind, "model_name", "Frozen LMI1 registry entry",
						 NULL, NULL, AccessExclusiveLock);
	add_string_reloption(lmi_relopt_kind, "model_sha256", "Expected frozen model hash",
						 NULL, NULL, AccessExclusiveLock);
	DefineCustomIntVariable("lmi.probes", "Fixed number of learned lists searched",
							NULL, &lmi_probes, 1, 1, IVFFLAT_MAX_LISTS,
							PGC_USERSET, 0, NULL, NULL, NULL);
	DefineCustomBoolVariable("lmi.trace", "Emit learned scan work counters",
							 NULL, &lmi_trace, false, PGC_USERSET,
							 0, NULL, NULL, NULL);
	DefineCustomBoolVariable("lmi.profile", "Emit phase durations outside benchmarks",
							 NULL, &lmi_profile, false, PGC_USERSET,
							 0, NULL, NULL, NULL);
	DefineCustomBoolVariable("lmi.cache_model", "Cache one validated frozen model per relation in this backend",
							 NULL, &lmi_cache_model, false, PGC_USERSET,
							 0, NULL, NULL, NULL);
	MarkGUCPrefixReserved("lmi");'''),
     ('\tRelation\tindex;', '\tRelation\tindex;\n\tbool learned;'),
     ('\tindex_close(index, NoLock);', '\tlearned = LmiIsIndex(index);\n\tindex_close(index, NoLock);'),
     ('ratio = ((double) ivfflat_probes) / lists;', 'ratio = ((double) (learned ? lmi_probes : ivfflat_probes)) / lists;'),
     ('/*\n * Validate catalog entries', '''bytea *
lmi_learned_options(Datum options, bool validate)
{
	static const relopt_parse_elt table[] = {
		{"lists", RELOPT_TYPE_INT, offsetof(IvfflatOptions, lists)},
		{"model_name", RELOPT_TYPE_STRING, offsetof(IvfflatOptions, model_offset)},
		{"model_sha256", RELOPT_TYPE_STRING, offsetof(IvfflatOptions, digest_offset)},
	};

	return (bytea *) build_reloptions(options, validate, lmi_relopt_kind,
									 sizeof(IvfflatOptions), table, lengthof(table));
}

/*
 * Validate catalog entries'''))
handler = src / "ivfflat.c"
with handler.open("a") as stream:
    stream.write('''
/* Raw float32 inference diagnostic for independently prepared fixtures. */
FUNCTION_PREFIX PG_FUNCTION_INFO_V1(ivf_lmi_logits);
Datum
ivf_lmi_logits(PG_FUNCTION_ARGS)
{
	bytea *bytes = PG_GETARG_BYTEA_PP(0);
	Vector *input = PG_GETARG_VECTOR_P(1);
	unsigned char *raw = (unsigned char *) VARDATA_ANY(bytes);
	Size len = VARSIZE_ANY_EXHDR(bytes);
	LmiModel *model;
	float *logits;
	Datum *values;

	if (len < 16)
		elog(ERROR, "truncated LMI model");
	model = LmiDecode(raw, len, input->dim, LmiReadU32(raw + 12));
	logits = LmiPredict(model, PointerGetDatum(input));
	values = palloc_array(Datum, model->buckets);
	for (int i = 0; i < model->buckets; i++)
		values[i] = Float4GetDatum(logits[i]);
	PG_RETURN_ARRAYTYPE_P(construct_array_builtin(values, model->buckets, FLOAT4OID));
}
bytea *
lmi_exact_options(Datum options, bool validate)
{
	return lmi_learned_options(options, validate);
}

/* Own the registration in the same binary as the reused callbacks. */
FUNCTION_PREFIX PG_FUNCTION_INFO_V1(ivf_lmi_handler);
Datum
ivf_lmi_handler(PG_FUNCTION_ARGS)
{
	IndexAmRoutine *am = (IndexAmRoutine *) DatumGetPointer(ivfflathandler(fcinfo));
	am->amoptions = lmi_learned_options;
	am->amcanbuildparallel = false;
	am->amparallelvacuumoptions = 0;
	PG_RETURN_POINTER(am);
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(ivf_lmi_exact_handler);
Datum
ivf_lmi_exact_handler(PG_FUNCTION_ARGS)
{
	IndexAmRoutine *am = (IndexAmRoutine *) DatumGetPointer(ivf_lmi_handler(fcinfo));
	am->amoptions = lmi_exact_options;
	PG_RETURN_POINTER(am);
}
''')

edit("ivfbuild.c",
     ('Datum		value = PointerGetDatum(PG_DETOAST_DATUM(values[0]));\n\n\t/* Normalize if needed */',
      'Datum		value = PointerGetDatum(PG_DETOAST_DATUM(values[0]));\n\tDatum rawValue = value;\n\n\t/* Normalize if needed */'),
     ('slot->tts_values[2] = value;', 'slot->tts_values[2] = LmiExactScores(buildstate->index) ? rawValue : value;'),
     ('#include "ivfflat.h"', '#include "ivfflat.h"\n#include "lmi_router.h"'),
     ('	/* Find the list that minimizes the distance */', '''	/* Build and insert use the same normalized input and frozen argmax. */
	if (buildstate->lmiModel != NULL)
		closestCenter = LmiAssign(buildstate->lmiModel, value);
	else
	/* Find the list that minimizes the distance */'''),
     ('/*\n * Create list pages', '''/* Append the complete frozen model before publishing its metapage pointer.
 * The relation is under construction and not available to index scans. */
static void
WriteLmiModel(Relation index, const LmiModel *model)
{
	LmiMeta meta = {0};
	Buffer buf;
	Page page;
	GenericXLogState *state;
	IvfflatMetaPage header;

	meta.first = InvalidBlockNumber;
	meta.bytes = model->bytes;
	memcpy(meta.digest, model->digest, sizeof(meta.digest));
	for (Size offset = 0; offset < model->bytes; offset += LMI_CHUNK)
	{
		BlockNumber current;
		Size bytes = Min(LMI_CHUNK, model->bytes - offset);

		CHECK_FOR_INTERRUPTS();
		buf = IvfflatNewBuffer(index, MAIN_FORKNUM);
		current = BufferGetBlockNumber(buf);
		if (!BlockNumberIsValid(meta.first))
			meta.first = current;
		if (current != meta.first + offset / LMI_CHUNK)
			elog(ERROR, "LMI model pages are not contiguous");
		IvfflatInitRegisterPage(index, &buf, &page, &state);
		memcpy(PageGetContents(page), model->raw + offset, bytes);
		((PageHeader) page)->pd_lower = MAXALIGN(SizeOfPageHeaderData) + bytes;
		IvfflatCommitBuffer(buf, state);
	}
	buf = ReadBuffer(index, IVFFLAT_METAPAGE_BLKNO);
	LockBuffer(buf, BUFFER_LOCK_EXCLUSIVE);
	state = GenericXLogStart(index);
	page = GenericXLogRegisterBuffer(state, buf, 0);
	header = IvfflatPageGetMeta(page);
	header->version = LmiMetaVersion(index);
	memcpy(header + 1, &meta, sizeof(meta));
	((PageHeader) page)->pd_lower = (char *) (header + 1) + sizeof(meta) - (char *) page;
	IvfflatCommitBuffer(buf, state);
}

/*
 * Create list pages'''),
     ('	if (buildstate->heap != NULL)\n		parallel_workers =', '	if (buildstate->heap != NULL && buildstate->lmiModel == NULL)\n		parallel_workers ='),
     ('''	InitBuildState(buildstate, heap, index, indexInfo);

	ComputeCenters(buildstate);

	/* Create pages */
	CreateMetaPage(index, buildstate->dimensions, buildstate->lists, forkNum);''', '''	InitBuildState(buildstate, heap, index, indexInfo);
	if (LmiIsIndex(index) &&
		(forkNum != MAIN_FORKNUM || indexInfo->ii_Concurrent ||
		 index->rd_rel->relpersistence != RELPERSISTENCE_PERMANENT))
		ereport(ERROR, (errcode(ERRCODE_FEATURE_NOT_SUPPORTED),
						errmsg("learned LMI requires a regular build on a logged table")));
	buildstate->lmiModel = LmiImport(index, buildstate->dimensions, buildstate->lists);
	if (buildstate->lmiModel != NULL)
	{
		/* Keep directory entry widths unchanged. Their vector bodies are
		 * placeholders; only the list ordinal and block links are used. */
		void *placeholder;
		if (buildstate->lmiModel->half_input)
		{
			HalfVector *v = InitHalfVector(buildstate->dimensions);
			memset(v->x, 0, sizeof(*v->x) * buildstate->dimensions);
			placeholder = v;
		}
		else
		{
			Vector *v = InitVector(buildstate->dimensions);
			memset(v->x, 0, sizeof(*v->x) * buildstate->dimensions);
			placeholder = v;
		}
		for (int i = 0; i < buildstate->lists; i++)
			VectorArraySet(buildstate->centers, i, (Pointer) placeholder);
		buildstate->centers->length = buildstate->lists;
		pfree(placeholder);
	}
	else
		ComputeCenters(buildstate);

	/* Create pages */
	CreateMetaPage(index, buildstate->dimensions, buildstate->lists, forkNum);'''),
     ('	FreeBuildState(buildstate);\n}', '	if (buildstate->lmiModel != NULL)\n	{\n		WriteLmiModel(index, buildstate->lmiModel);\n		pfree(buildstate->lmiModel->raw);\n		pfree(buildstate->lmiModel);\n	}\n	FreeBuildState(buildstate);\n}'))

edit("ivfinsert.c",
     ('	Datum		value;', '	Datum		value;\n	Datum		rawValue;'),
     ('	value = PointerGetDatum(PG_DETOAST_DATUM(values[0]));',
      '	value = PointerGetDatum(PG_DETOAST_DATUM(values[0]));\n	rawValue = value;'),
     ('	itup = index_form_tuple(RelationGetDescr(index), &value, isnull);',
      '	itup = index_form_tuple(RelationGetDescr(index), LmiExactScores(index) ? &rawValue : &value, isnull);'),
     ('#include "ivfflat.h"', '#include "ivfflat.h"\n#include "lmi_router.h"'),
     ('	Oid			collation;\n', '''	Oid			collation;
	int ordinal = 0;
	int target = -1;

	if (LmiIsIndex(index))
	{
		int dims, lists;
		LmiModel *model;

		IvfflatGetMetaPageInfo(index, &lists, &dims);
		model = LmiLoad(index, dims, lists);
		target = LmiAssign(model, values[0]);
		if (!model->cached) pfree(model);
	}
'''),
     ('			distance = DatumGetFloat8(FunctionCall2Coll(procinfo, collation, values[0], PointerGetDatum(&list->center)));', '''			if (target >= 0)
			{
				if (ordinal++ != target)
					continue;
				*insertPage = list->insertPage;
				listInfo->blkno = nextblkno;
				listInfo->offno = offno;
				UnlockReleaseBuffer(cbuf);
				return;
			}
			distance = DatumGetFloat8(FunctionCall2Coll(procinfo, collation, values[0], PointerGetDatum(&list->center)));'''),
     ('		UnlockReleaseBuffer(cbuf);\n	}\n}', '''		UnlockReleaseBuffer(cbuf);
	}
	if (target >= 0)
		elog(ERROR, "LMI insert bucket missing from index directory");
}'''))

edit("ivfscan.c",
     ('#include "ivfflat.h"', '#include "ivfflat.h"\n#include "lmi_router.h"'),
     ('	double		maxDistance = DBL_MAX;', '''	double		maxDistance = DBL_MAX;
	int ordinal = 0;
	int *ranks = NULL;
	bool learned = LmiIsIndex(scan->indexRelation);

	if (learned)
	{
		int lists;
		LmiModel *model;

		IvfflatGetMetaPageInfo(scan->indexRelation, &lists, NULL);
		model = LmiLoad(scan->indexRelation, so->dimensions, lists);
		if (DatumGetPointer(value) == NULL)
			ereport(ERROR, (errcode(ERRCODE_NULL_VALUE_NOT_ALLOWED),
							errmsg("LMI cosine query must not be NULL")));
		ranks = LmiRanks(model, value);
		if (!model->cached) pfree(model);
	}'''),
     ('			distance = DatumGetFloat8(so->distfunc(so->procinfo, so->collation, PointerGetDatum(&list->center), value));', '''			if (learned)
			{
				if (ordinal >= so->LearnedListCount)
					elog(ERROR, "LMI index has excess directory entries");
				distance = ranks[ordinal++];
			}
			else
				distance = DatumGetFloat8(so->distfunc(so->procinfo, so->collation, PointerGetDatum(&list->center), value));'''),
     ('	Assert(pairingheap_is_empty(so->listQueue));', '''	Assert(pairingheap_is_empty(so->listQueue));
	if (learned)
	{
		if (ordinal != so->LearnedListCount)
			elog(ERROR, "LMI index directory is incomplete");
		pfree(ranks);
	}'''),
     ('	if (ivfflat_iterative_scan != IVFFLAT_ITERATIVE_SCAN_OFF)\n		maxProbes =', '	if (LmiIsIndex(index))\n		maxProbes = probes = lmi_probes;\n	else if (ivfflat_iterative_scan != IVFFLAT_ITERATIVE_SCAN_OFF)\n		maxProbes ='),
     ('	so->probes = probes;', '	so->LearnedListCount = lists;\n	so->probes = probes;'),
     ('so->distfunc(so->procinfo, so->collation, datum, value)',
      'so->distfunc(so->procinfo, so->collation, datum, scoreValue)'),
     ('	int			batchProbes = 0;', '	int			batchProbes = 0;\n	uint64		scored = 0;\n	instr_time timer;\n	const bool profile = lmi_profile && LmiIsIndex(scan->indexRelation);\n	Datum scoreValue = LmiExactScores(scan->indexRelation) ? scan->orderByData->sk_argument : value;\n	if (profile) LmiTimerStart(&timer);'),
     ('				tuplesort_puttupleslot(so->sortstate, slot);', '				tuplesort_puttupleslot(so->sortstate, slot);\n				scored++;'),
     ('	tuplesort_performsort(so->sortstate);', '''	if (profile)
	{
		LmiTimerLog(&timer, "candidate_pages_and_scoring");
		LmiTimerStart(&timer);
	}
	tuplesort_performsort(so->sortstate);
	if (profile) LmiTimerLog(&timer, "candidate_sort");
	if (lmi_trace && LmiIsIndex(scan->indexRelation))
		elog(NOTICE, "LMI route: probes=%d scored=" UINT64_FORMAT " fallbacks=0",
			 so->probes, scored);'''))
edit("ivfflat.h", ("typedef struct IvfflatScanOpaqueData\n{", "typedef struct IvfflatScanOpaqueData\n{\n	int LearnedListCount;"))

# DLI v0.1 has a separate AM identity but reuses LMI callbacks. Its public lists count
# means learned buckets; the physical directory reserves one extra buffer list.
edit("ivfflat.c",
     ("int lmi_probes;\nbool lmi_trace;", "int lmi_probes;\nint dli_probes;\nbool dli_trace;\nbool lmi_trace;"),
     ('DefineCustomBoolVariable("lmi.trace",', """DefineCustomIntVariable("dli.probes", "Learned buckets searched plus full insertion buffer",
\t\t\t\t\t\t\tNULL, &dli_probes, 1, 1, IVFFLAT_MAX_LISTS - 1,
\t\t\t\t\t\t\tPGC_USERSET, 0, NULL, NULL, NULL);
\tDefineCustomBoolVariable("dli.trace", "Emit DLI bucket and buffer candidate counts",
\t\t\t\t\t\t\t NULL, &dli_trace, false, PGC_USERSET,
\t\t\t\t\t\t\t 0, NULL, NULL, NULL);
\tMarkGUCPrefixReserved("dli");
\tDefineCustomBoolVariable("lmi.trace","""),
     ("learned = LmiIsIndex(index);", "learned = LmiModelIndex(index);"),
     ("ratio = ((double) (learned ? lmi_probes : ivfflat_probes)) / lists;",
      "ratio = ((double) (learned ? (DliIsIndex(index) ? dli_probes + 1 : lmi_probes) : ivfflat_probes)) / lists;"))

with (src / "ivfflat.c").open("a") as stream:
    stream.write("""

bytea *
dli_learned_options(Datum options, bool validate)
{
\tbytea *result = lmi_learned_options(options, validate);
\tIvfflatOptions *opts = (IvfflatOptions *) result;

\tif (validate && opts != NULL && opts->lists >= IVFFLAT_MAX_LISTS)
\t\tereport(ERROR, (errcode(ERRCODE_INVALID_PARAMETER_VALUE),
\t\t\t\t\t errmsg("DLI bucket count must leave room for its buffer list")));
\treturn result;
}

FUNCTION_PREFIX PG_FUNCTION_INFO_V1(ivf_dli_handler);
Datum
ivf_dli_handler(PG_FUNCTION_ARGS)
{
\tIndexAmRoutine *am = (IndexAmRoutine *) DatumGetPointer(ivf_lmi_handler(fcinfo));
\tam->amoptions = dli_learned_options;
\tPG_RETURN_POINTER(am);
}
""")

edit("ivfbuild.c",
     ("buildstate->lists = IvfflatGetLists(index);",
      "buildstate->lists = IvfflatGetLists(index) + (DliIsIndex(index) ? 1 : 0);"),
     ("if (LmiIsIndex(index) &&", "if (LmiModelIndex(index) &&"),
     ("buildstate->lmiModel = LmiImport(index, buildstate->dimensions, buildstate->lists);",
      "buildstate->lmiModel = LmiImport(index, buildstate->dimensions,\n\t\tDliIsIndex(index) ? buildstate->lists - 1 : buildstate->lists);"))

edit("ivfinsert.c",
     ("int dims, lists;\n\t\tLmiModel *model;\n\n\t\tIvfflatGetMetaPageInfo(index, &lists, &dims);\n\t\tmodel = LmiLoad(index, dims, lists);\n\t\ttarget = LmiAssign(model, values[0]);",
      "int dims, lists;\n\t\tint modelBuckets;\n\t\tLmiModel *model;\n\n\t\tIvfflatGetMetaPageInfo(index, &lists, &dims);\n\t\tmodelBuckets = DliIsIndex(index) ? lists - 1 : lists;\n\t\tmodel = LmiLoad(index, dims, modelBuckets);\n\t\ttarget = DliIsIndex(index) ? modelBuckets : LmiAssign(model, values[0]);"),
     ("if (LmiIsIndex(index))\n\t{\n\t\tint dims, lists;", "if (LmiModelIndex(index))\n\t{\n\t\tint dims, lists;"))

edit("ivfflat.h",
     ("\tint LearnedListCount;\n\tconst\t\tIvfflatTypeInfo *typeInfo;",
      "\tint LearnedListCount;\n\tint routeProbes;\n\tconst\t\tIvfflatTypeInfo *typeInfo;"))

edit("ivfscan.c",
     ("bool learned = LmiIsIndex(scan->indexRelation);",
      "bool learned = LmiModelIndex(scan->indexRelation);\n\tbool dli = DliIsIndex(scan->indexRelation);\n\tint routeProbes = dli ? so->routeProbes : so->maxProbes;\n\tBlockNumber bufferPage = InvalidBlockNumber;\n\tbool sawBuffer = false;"),
     ("model = LmiLoad(scan->indexRelation, so->dimensions, lists);",
      "model = LmiLoad(scan->indexRelation, so->dimensions, dli ? lists - 1 : lists);"),
     ("\t\t\tif (learned)\n\t\t\t{\n\t\t\t\tif (ordinal >= so->LearnedListCount)",
      "\t\t\tif (dli && ordinal == so->LearnedListCount)\n\t\t\t{\n\t\t\t\tbufferPage = list->startPage;\n\t\t\t\tsawBuffer = true;\n\t\t\t\tordinal++;\n\t\t\t\tcontinue;\n\t\t\t}\n\t\t\tif (learned)\n\t\t\t{\n\t\t\t\tif (ordinal >= so->LearnedListCount)"),
     ("if (listCount < so->maxProbes)", "if (listCount < routeProbes)"),
     ("if (listCount == so->maxProbes)", "if (listCount == routeProbes)"),
     ("\tfor (int i = listCount - 1; i >= 0; i--)\n\t\tso->listPages[i] = GetScanList(pairingheap_remove_first(so->listQueue))->startPage;",
      "\tfor (int i = listCount - 1; i >= 0; i--)\n\t\tso->listPages[i] = GetScanList(pairingheap_remove_first(so->listQueue))->startPage;\n\tif (dli)\n\t{\n\t\tif (!sawBuffer)\n\t\t\telog(ERROR, \"DLI index is missing its insertion buffer directory entry\");\n\t\tso->listPages[listCount++] = bufferPage;\n\t\tso->maxProbes = listCount;\n\t\tso->probes = listCount;\n\t}"),
     ("if (ordinal != so->LearnedListCount)\n\t\t\telog(ERROR, \"LMI index directory is incomplete\");",
      "if (ordinal != so->LearnedListCount + (dli ? 1 : 0))\n\t\t\telog(ERROR, \"learned index directory is incomplete\");"),
     ("if (LmiIsIndex(index))\n\t\tmaxProbes = probes = lmi_probes;",
      "if (DliIsIndex(index))\n\t{\n\t\tprobes = Min(dli_probes, lists - 1);\n\t\tmaxProbes = probes + 1;\n\t}\n\telse if (LmiIsIndex(index))\n\t\tmaxProbes = probes = lmi_probes;"),
     ("so->LearnedListCount = lists;", "so->LearnedListCount = DliIsIndex(index) ? lists - 1 : lists;\n\tso->routeProbes = DliIsIndex(index) ? probes : maxProbes;"),
     ("\tuint64\t\tscored = 0;", "\tuint64\t\tscored = 0;\n\tuint64\t\tbufferScored = 0;\n\tbool\t\tdli = DliIsIndex(scan->indexRelation);"),
     ("\t\tBlockNumber searchPage = so->listPages[so->listIndex++];",
      "\t\tint currentList = so->listIndex;\n\t\tbool bufferList = dli && currentList == so->maxProbes - 1;\n\t\tBlockNumber searchPage = so->listPages[so->listIndex++];"),
     ("\t\t\t\tscored++;", "\t\t\t\tscored++;\n\t\t\t\tif (bufferList) bufferScored++;"),
     ("\tif (lmi_trace && LmiIsIndex(scan->indexRelation))\n\t\telog(NOTICE, \"LMI route: probes=%d scored=\" UINT64_FORMAT \" fallbacks=0\",\n\t\t\t so->probes, scored);",
      "\tif (lmi_trace && LmiIsIndex(scan->indexRelation))\n\t\telog(NOTICE, \"LMI route: probes=%d scored=\" UINT64_FORMAT \" fallbacks=0\",\n\t\t\t so->probes, scored);\n\tif (dli_trace && DliIsIndex(scan->indexRelation))\n\t\telog(NOTICE, \"DLI route: learned_buckets=%d buffer_candidates=\" UINT64_FORMAT \" scored=\" UINT64_FORMAT \" fallbacks=0\",\n\t\t\t so->routeProbes, bufferScored, scored);"))
