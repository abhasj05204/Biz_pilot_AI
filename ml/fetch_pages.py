"""Collect small Wikidata responses. Upstream query order can vary between calls."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import csv
import sys
from fetch_wikidata import fetch

def collect(directory):
    directory.mkdir(exist_ok=False, parents=True)
    template = Path(__file__).with_name('wikidata_companies.rq').read_text()
    def page(offset):
        path = directory/f'page-{offset}.rq'
        path.write_text(template.replace('LIMIT 10000', f'LIMIT 5000 OFFSET {offset}'))
        result = path.with_suffix('.csv')
        fetch(path,result,'https://github.com/abhasj05204/Biz_pilot_AI')
        return result
    seen = set()
    with ThreadPoolExecutor(max_workers=2) as pool:
        files = list(pool.map(page,[0,5000]))
    with (directory/'raw.csv').open('x', newline='',encoding='utf-8') as output:
        writer=csv.writer(output)
        for i,path in enumerate(files):
            with path.open(encoding='utf-8-sig',newline='') as source:
                reader=csv.reader(source)
                header=next(reader)
                if not i:
                    expected=header
                    writer.writerow(header)
                if header != expected:
                    raise ValueError('Incompatible headers')
                for row in reader:
                    if tuple(row) not in seen:
                        writer.writerow(row)
                        seen.add(tuple(row))
    print('Distinct rows',len(seen))

if __name__=='__main__':
    collect(Path(sys.argv[1]))
