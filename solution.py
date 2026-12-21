
import argparse
import random
import re
import sys
import time

from hash_table import ChainingHashTable, poly_hash_64
from max_heap import k_smallest_heap

HEADER_RE = re.compile(rb'K[ \t]+([0-9]+)\Z')
RNG = random.Random(14668)


def tokenize(text: bytes):
    words = []
    word = bytearray()
    i = 0
    n = len(text)
    while i < n:
        b = text[i]
        c = None
        step = 1
        if 48 <= b <= 57 or 97 <= b <= 122:
            c = bytes((b,))
        elif 65 <= b <= 90:
            c = bytes((b + 32,))
        elif b == 0xD0 and i + 1 < n:
            b2 = text[i + 1]
            if 0xB0 <= b2 <= 0xBF:
                c = text[i:i + 2]
                step = 2
            elif 0x90 <= b2 <= 0x9F:
                c = bytes((0xD0, b2 + 32))
                step = 2
            elif 0xA0 <= b2 <= 0xAF:
                c = bytes((0xD1, b2 - 0x20))
                step = 2
            elif b2 == 0x81:
                c = b'\xd1\x91'
                step = 2
        elif b == 0xD1 and i + 1 < n:
            b2 = text[i + 1]
            if 0x80 <= b2 <= 0x8F or b2 == 0x91:
                c = text[i:i + 2]
                step = 2
        if c is None:
            if word:
                words.append(bytes(word))
                word.clear()
        else:
            word.extend(c)
        i += step
    if word:
        words.append(bytes(word))
    words.sort()
    unique = []
    previous = None
    for word in words:
        if word != previous:
            unique.append(word)
            previous = word
    return unique


def vectorize_train(text: bytes, vocabulary: ChainingHashTable):
    ids = []
    for word in tokenize(text):
        index = vocabulary.find(word)
        if index is None:
            index = vocabulary.size()
            vocabulary.insert(word, index)
        ids.append(index)
    ids.sort()
    return ids


def vectorize_query(text: bytes, vocabulary: ChainingHashTable):
    ids = []
    unknown_count = 0
    for word in tokenize(text):
        index = vocabulary.find(word)
        if index is None:
            unknown_count += 1
        else:
            ids.append(index)
    ids.sort()
    return ids, unknown_count


def distance(a, b, unknown_count):
    i = j = common = 0
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            common += 1
            i += 1
            j += 1
        elif a[i] < b[j]:
            i += 1
        else:
            j += 1
    return len(a) + len(b) + unknown_count - 2 * common


def k_smallest_select(candidates, k):
    a = candidates[:]
    if k >= len(a):
        return sorted(a)
    left, right = 0, len(a) - 1
    target = k - 1
    while left <= right:
        pivot = a[RNG.randrange(left, right + 1)]
        lt = i = left
        gt = right
        while i <= gt:
            if a[i] < pivot:
                a[lt], a[i] = a[i], a[lt]
                lt += 1
                i += 1
            elif a[i] > pivot:
                a[i], a[gt] = a[gt], a[i]
                gt -= 1
            else:
                i += 1
        if target < lt:
            right = lt - 1
        elif target > gt:
            left = gt + 1
        else:
            break
    return sorted(a[:k])


def choose(candidates, k, method):
    k = min(k, len(candidates))
    if method == 'sort':
        return sorted(candidates)[:k]
    if method == 'heap':
        return k_smallest_heap(candidates, k)
    return k_smallest_select(candidates, k)


def classify(neighbors, labels_by_line):
    votes = {}
    winning = None
    best_count = 0
    for _, line in neighbors:
        label = labels_by_line[line]
        count = votes.get(label, 0) + 1
        votes[label] = count
        if count > best_count:
            best_count = count
            winning = label
    return winning


def process(input_path, output_path, method, bench=False):
    started = time.perf_counter()
    with open(input_path, 'rb') as f:
        lines = f.read().split(b'\n')
    if lines and lines[-1] == b'':
        lines.pop() 
    lines_count = len(lines)
    numbered = ((i, raw.strip(b' \t\r')) for i, raw in enumerate(lines, 1))
    nonempty = ((i, row) for i, row in numbered if row)

    with open(output_path, 'w', encoding='utf-8', newline='\n') as out:
        head = next(nonempty, None)
        if head is None:
            out.write('ERROR 1 bad_header\n')
            return
        match = HEADER_RE.fullmatch(head[1])
        if match is None or len(match.group(1)) > 20:
            out.write(f'ERROR {head[0]} bad_header\n')
            return
        k = int(match.group(1))
        if not 1 <= k <= 10**9:
            out.write(f'ERROR {head[0]} bad_header\n')
            return
        train_header = next(nonempty, None)
        if train_header is None:
            out.write(f'ERROR {lines_count + 1} bad_header\n')
            return
        if train_header[1] != b'TRAIN':
            out.write(f'ERROR {train_header[0]} bad_header\n')
            return

        vocabulary = ChainingHashTable(hash_func=poly_hash_64)
        train = []
        vector_cache = {}  
        labels_by_line = {}  
        queries = []
        errors = []
        in_queries = False
        for line_no, raw in nonempty:
            if in_queries:
                queries.append(raw)
            elif raw == b'QUERY':
                in_queries = True
            else:
                if b'||' not in raw:
                    errors.append(f'ERROR {line_no} bad_train_line\n')
                    continue
                label, body = raw.split(b'||', 1)
                label = label.strip(b' \t')
                if not label or any(c in b' \t' for c in label):
                    errors.append(f'ERROR {line_no} bad_train_line\n')
                    continue
                labels_by_line[line_no] = label.decode('utf-8', errors='surrogateescape')
            
                words = vector_cache.get(body)
                if words is None:
                    words = vectorize_train(body, vocabulary)
                    vector_cache[body] = words
                train.append((line_no, words))

        for error in errors:
            out.write(error)
        elapsed_select = 0.0
        for qno, query in enumerate(queries, 1):
            if not train:
                out.write(f'Q {qno} -\n')
                continue
            query_ids, unknown_count = vectorize_query(query, vocabulary)
            dist_cache = {}
            candidates = []
            for line, words in train:
                identity = id(words)
                d = dist_cache.get(identity)
                if d is None:
                    d = distance(words, query_ids, unknown_count)
                    dist_cache[identity] = d
                candidates.append((d, line))
            t = time.perf_counter()
            selected = choose(candidates, k, method)
            elapsed_select += time.perf_counter() - t
            label = classify(selected, labels_by_line)
            neighbors = ' '.join(f'{line}:{dist}' for dist, line in selected)
            out.write(f'Q {qno} {label} {neighbors}\n')
    if bench:
        print(f'selection_seconds={elapsed_select:.9f} total_seconds={time.perf_counter()-started:.9f}', file=sys.stderr)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--method', choices=('sort', 'heap', 'select'), required=True)
    parser.add_argument('--bench', action='store_true')
    parser.add_argument('input')
    parser.add_argument('output')
    args = parser.parse_args()
    try:
        process(args.input, args.output, args.method, args.bench)
    except (OSError, MemoryError, ValueError, OverflowError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
