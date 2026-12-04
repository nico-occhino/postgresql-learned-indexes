"""Summarise the frozen boundary census, refusing to hide incomplete inputs."""
import collections, json, sys

def summarize(data):
    counts=collections.Counter(); flips=collections.Counter(); incomplete=[]; cells=[]
    for r in data['runs']:
        identity=r['identity']; study=identity['study']
        if r['groups'] == 0:
            incomplete.append({'identity':identity,'reason':'no eligible batch/panel groups'})
        for x in r['exact_boundary_cells']:
            counts[study]+=1
            if x['selection_flips']: flips[study]+=1
            cells.append({'identity':identity,**x})
    for e in data['errors']: incomplete.append(e)
    return {'status':'incomplete' if incomplete else 'requires schedule coverage verification',
            'successful_manifest_entries':len(data['runs']), 'errors_or_empty_entries':len(incomplete),
            'exact_boundary_counts_by_study':dict(counts), 'selection_flip_counts_by_study':dict(flips),
            'incomplete':incomplete, 'boundary_cells':cells,
            'note':'Counts are by manifest entry and can duplicate the same physical cell across studies. '
                   'Full batch and panel coverage must be checked separately before these are final.'}

if __name__ == '__main__':
    with open(sys.argv[1]) as f: data=json.load(f)
    with open(sys.argv[2],'x') as f:json.dump(summarize(data),f,indent=2,allow_nan=False);f.write('\n')
