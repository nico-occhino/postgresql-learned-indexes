"""Read-only per-arm relation inventory for M-PG disposable databases.

CLI's selector is a shared extension relation. Attribute it in full only in a
database dedicated to one arm; do not pretend its pages belong to one index
when other experiments occupy it. Heap bytes are reported separately.
"""
from native.dli.experiments.task43_arms import arm_spec


def inventory(db, arm, heap, indexes, *, dedicated_database=False):
    spec=arm_spec(arm)
    indexes=list(indexes)
    if not heap or not indexes or len(indexes)!=len(set(indexes)) or heap in indexes:
        raise ValueError('distinct explicit heap and index relations required')
    if spec.side_relations and not dedicated_database:
        raise ValueError('CLI selector attribution requires a dedicated arm database')
    def relation(name):
        oid,kind,main,total=db.execute(
            'SELECT c.oid,c.relkind,pg_relation_size(c.oid),pg_total_relation_size(c.oid) '
            'FROM pg_class c WHERE c.oid=%s::regclass', (name,)).fetchone()
        return {'relation':name,'oid':oid,'kind':kind,'main_bytes':main,'total_bytes':total}
    heap_row=relation(heap)
    if heap_row['kind']!='r':
        raise ValueError('ordinary heap relation required')
    # pg_table_size includes TOAST/FSM/VM but excludes this heap's indexes.
    heap_row['table_bytes_excluding_indexes']=db.execute('SELECT pg_table_size(%s::regclass)',(heap,)).fetchone()[0]
    index_rows=[relation(name) for name in indexes]
    if any(row['kind']!='i' for row in index_rows):
        raise ValueError('index relation required')
    side_rows=[relation(name) for name in spec.side_relations]
    oids=[row['oid'] for row in [heap_row,*index_rows,*side_rows]]
    if len(oids)!=len(set(oids)):
        raise ValueError('duplicate relation identity would double count space')
    return {'arm':arm,'heap':heap_row,'indexes':index_rows,'side_relations':side_rows,
            'index_and_side_bytes':sum(r['total_bytes'] for r in index_rows+side_rows),
            'measurement':'PostgreSQL relation sizes; not process memory or filesystem F'}
