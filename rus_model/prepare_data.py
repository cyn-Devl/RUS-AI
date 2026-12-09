"""Combine documented, permitted text files into the RUS training corpus."""
import argparse
import csv
import hashlib
import re
import random
from pathlib import Path

END_OF_TURN = "<|end_of_turn|>"


def annotate_assistant_turns(block):
    """Teach RUS an explicit boundary after each complete assistant response."""
    lines = block.splitlines()
    role_lines = [
        index for index, line in enumerate(lines)
        if re.match(r"^[ \t]*(?:User|RUS)\s*:", line, flags=re.IGNORECASE)
    ]
    for position, start in enumerate(role_lines):
        if not re.match(r"^[ \t]*RUS\s*:", lines[start], flags=re.IGNORECASE):
            continue
        end = role_lines[position + 1] - 1 if position + 1 < len(role_lines) else len(lines) - 1
        last_content = next(
            (index for index in range(end, start, -1) if lines[index].strip()),
            start,
        )
        if END_OF_TURN not in lines[last_content]:
            lines[last_content] = lines[last_content].rstrip() + " " + END_OF_TURN
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description='Prepare a documented, role-aware RUS corpus.')
    parser.add_argument('--input-dir', default='data/raw')
    parser.add_argument('--manifest', default='data/sources.csv')
    parser.add_argument('--output', default='data/train.txt')
    parser.add_argument('--min-bytes', type=int, default=10000)
    parser.add_argument('--max-documents-per-source', type=int, default=12000, help='Deterministic reservoir cap per approved source; 0 keeps every unique document.')
    parser.add_argument('--seed', type=int, default=42, help='Seed for reproducible per-source sampling.')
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

    if args.max_documents_per_source < 0:
        raise SystemExit('--max-documents-per-source cannot be negative.')

    pieces = []
    rng = random.Random(args.seed)
    source_stats = {}
    seen_files = set()
    seen_documents = set()
    total_files = 0
    duplicate_documents = 0
    for path in sorted(input_dir.glob('*.txt')):
        if path.name not in approved:
            print(f'SKIP {path.name}: no complete manifest entry with permission_confirmed=yes')
            continue
        content = path.read_text(encoding='utf-8').strip()
        if not content:
            print(f'SKIP {path.name}: empty file')
            continue
        digest = hashlib.sha256(content.encode('utf-8')).hexdigest()
        if digest in seen_files:
            print(f'SKIP {path.name}: duplicate file content')
            continue
        seen_files.add(digest)
        added_from_file = 0
        candidates_from_file = 0
        selected = []
        for block in content.split('\n\n'):
            block = block.strip()
            normalized = ' '.join(block.casefold().split())
            if not normalized:
                continue
            if normalized in seen_documents:
                duplicate_documents += 1
                continue
            seen_documents.add(normalized)
            candidates_from_file += 1
            prepared = annotate_assistant_turns(block)
            cap = args.max_documents_per_source
            if cap == 0 or len(selected) < cap:
                selected.append(prepared)
            else:
                replacement = rng.randrange(candidates_from_file)
                if replacement < cap:
                    selected[replacement] = prepared
        added_from_file = len(selected)
        pieces.extend(selected)
        source_stats[path.name] = (candidates_from_file, added_from_file)
        if added_from_file:
            total_files += 1

    if not pieces:
        raise SystemExit('No approved text documents found. Add .txt files and document their licenses and permissions in data/sources.csv.')
    corpus = '\n\n'.join(pieces) + '\n'
    size = len(corpus.encode('utf-8'))
    if size < args.min_bytes:
        raise SystemExit(f'Corpus has {size:,} UTF-8 bytes; at least {args.min_bytes:,} are required for this preparation step. Add more suitable material.')

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(corpus, encoding='utf-8')
    document_count = sum(1 for block in corpus.split('\n\n') if block.strip())
    assistant_turns = corpus.count(END_OF_TURN)
    print(f'Prepared {total_files} approved source files and {document_count:,} unique examples: {size:,} UTF-8 bytes -> {output}')
    print(f'Removed {duplicate_documents:,} duplicate examples across approved files.')
    for filename, (candidates, kept) in source_stats.items():
        print(f'SOURCE {filename}: selected {kept:,} of {candidates:,} unique documents')
    if args.max_documents_per_source:
        print(f'Applied a deterministic cap of {args.max_documents_per_source:,} documents per source (seed {args.seed}).')
    print(f'Added {assistant_turns:,} explicit assistant end-of-turn markers.')
    print('This checks provenance and basic formatting, not content quality or legal advice. Review sources before training.')


if __name__ == '__main__':
    main()
