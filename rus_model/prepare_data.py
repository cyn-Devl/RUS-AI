"""Combine documented, permitted text files into the RUS training corpus."""
import argparse
import csv
import hashlib
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description='Prepare a documented text corpus for RUS.')
    parser.add_argument('--input-dir', default='data/raw')
    parser.add_argument('--manifest', default='data/sources.csv')
    parser.add_argument('--output', default='data/train.txt')
    parser.add_argument('--min-bytes', type=int, default=10000)
    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    manifest_path = Path(args.manifest)
    if not manifest_path.exists():
        raise SystemExit(f'Missing {manifest_path}. Copy data/sources.csv.example to data/sources.csv and document every source.')
    if not input_dir.exists():
        raise SystemExit(f'Missing {input_dir}. Add permitted UTF-8 .txt files there first.')

    with manifest_path.open('r', encoding='utf-8', newline='') as handle:
        rows = list(csv.DictReader(handle))
    approved = {}
    for row in rows:
        filename = (row.get('filename') or '').strip()
        source = (row.get('source') or '').strip()
        license_name = (row.get('license') or '').strip()
        permission = (row.get('permission_confirmed') or '').strip().lower()
        if filename and source and license_name and permission == 'yes':
            approved[filename] = row

    pieces = []
    seen = set()
    total_files = 0
    for path in sorted(input_dir.glob('*.txt')):
        if path.name not in approved:
            print(f'SKIP {path.name}: no complete manifest entry with permission_confirmed=yes')
            continue
        content = path.read_text(encoding='utf-8').strip()
        if not content:
            print(f'SKIP {path.name}: empty file')
            continue
        digest = hashlib.sha256(content.encode('utf-8')).hexdigest()
        if digest in seen:
            print(f'SKIP {path.name}: duplicate content')
            continue
        seen.add(digest)
        pieces.append(content)
        total_files += 1

    if not pieces:
        raise SystemExit('No approved text files found. Add .txt files and document their licenses and permissions in data/sources.csv.')
    corpus = '\n\n'.join(pieces) + '\n'
    size = len(corpus.encode('utf-8'))
    if size < args.min_bytes:
        raise SystemExit(f'Corpus has {size:,} UTF-8 bytes; at least {args.min_bytes:,} are required for this preparation step. Add more suitable material.')

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(corpus, encoding='utf-8')
    document_count = sum(1 for block in corpus.split('\n\n') if block.strip())
    print(f'Prepared {total_files} approved files and {document_count:,} independent examples: {size:,} UTF-8 bytes -> {output}')
    print('This checks provenance and basic formatting, not content quality or legal advice. Review sources before training.')

if __name__ == '__main__':
    main()
