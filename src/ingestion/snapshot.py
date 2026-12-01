"""One explicit inventory for the current pipeline, split storage and verification."""

from hashlib import file_digest,sha256 as hash_bytes
from itertools import zip_longest
import pyarrow.parquet as pq
import json
from pathlib import Path
from contextlib import contextmanager
from uuid import uuid4


MANIFEST=Path('data/snapshot_manifest.json')
PART_BYTES=95_000_000


@contextmanager
def build_directory(parent,prefix='.build-'):
    """Windows-readable staging; failed builds remain available for diagnosis."""
    parent=Path(parent).resolve()
    path=parent/(prefix+uuid4().hex)
    if not path.is_relative_to(parent):
        raise ValueError('Invalid build directory')
    path.mkdir(mode=0o777)
    try:
        yield path
    finally:
        if not any(path.iterdir()):
            path.rmdir()


def canonicalize_text(root):
    """Normalize owned publication text before computing any artifact digest."""
    for directory in ('data','reports','metadata'):
        for path in (Path(root)/directory).rglob('*'):
            if path.is_file() and path.suffix in ('.json','.csv','.md','.txt','.yml','.yaml','.sha256'):
                content=path.read_bytes()
                if b'\r\n' in content:
                    path.write_bytes(content.replace(b'\r\n',b'\n'))


def sha256(path):
    with Path(path).open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()


def text_sha256(path):
    """Fingerprint source text with canonical LF; artifact SHA remains byte exact."""
    return hash_bytes(Path(path).read_bytes().replace(b'\r\n',b'\n')).hexdigest()


def ordered_values_sha256(path,columns):
    """Hash ordered logical values without Parquet compression/build metadata."""
    digest=hash_bytes()
    with pq.ParquetFile(path) as parquet:
        for batch in parquet.iter_batches(columns=columns,batch_size=16384):
            for row in batch.to_pylist():
                value=json.dumps([row[name] for name in columns],ensure_ascii=False,separators=(',',':'),default=str)
                digest.update((value+'\n').encode('utf-8'))
    return digest.hexdigest()


def safe(root,name):
    path=(root/name).resolve()
    if Path(name).is_absolute() or not path.is_relative_to(root.resolve()):
        raise ValueError(f'Invalid manifest path: {name}')
    return path


def record(root,source,paths=None):
    root=Path(root)
    if paths is None:
        paths=[p for directory in ('data','reports','metadata') for p in (root/directory).rglob('*')
               if p.is_file() and p!=root/MANIFEST and 'runs' not in p.relative_to(root).parts
               and not p.name.endswith('.part-001') and '.part-' not in p.name]
    artifacts={p.relative_to(root).as_posix():{'sha256':sha256(p),'bytes':p.stat().st_size} for p in sorted(paths)}
    payload={'version':2,'loaded_at':source['loaded_at'],'origin':source['origin'],'artifacts':artifacts}
    (root/MANIFEST).parent.mkdir(parents=True,exist_ok=True)
    (root/MANIFEST).write_text(json.dumps(payload,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n')
    return payload


def verify(root,*,restore=True):
    root=Path(root).resolve()
    manifest=json.loads((root/MANIFEST).read_text(encoding='utf-8'))
    if not manifest.get('artifacts'):
        raise ValueError('No artifacts to verify')
    for relative,entry in manifest['artifacts'].items():
        path=safe(root,relative)
        parts=entry.get('parts',{})
        for part,digest in parts.items():
            stored=safe(root,part)
            if sha256(stored)!=digest:
                raise ValueError(f'Split artifact changed: {part}')
        if not path.exists() and parts and restore:
            temporary=path.with_suffix(path.suffix+'.tmp')
            try:
                with temporary.open('xb') as stream:
                    for name in sorted(parts):
                        with safe(root,name).open('rb') as part:
                            while block:=part.read(1024*1024):
                                stream.write(block)
                if sha256(temporary)!=entry['sha256']:
                    raise ValueError(f'Restored artifact changed: {relative}')
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
        if not path.is_file() or path.stat().st_size!=entry['bytes'] or sha256(path)!=entry['sha256']:
            raise ValueError(f'Artifact changed or missing: {relative}')
    return manifest


def split_large_files(root):
    root=Path(root)
    path=root/MANIFEST
    manifest=json.loads(path.read_text(encoding='utf-8'))
    excluded=[]
    for relative,entry in manifest['artifacts'].items():
        if entry['bytes']<=PART_BYTES:
            continue
        source=root/relative
        parts={}
        with source.open('rb') as stream:
            number=0
            while block:=stream.read(PART_BYTES):
                number+=1
                part=source.with_name(source.name+f'.part-{number:03}')
                part.write_bytes(block)
                parts[part.relative_to(root).as_posix()]=sha256(part)
        entry['parts']=parts
        excluded.append('/'+relative)
    path.write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n')
    return excluded


def compare_parquet(generated, reference):
    """Check types and every ordered value, ignoring execution-specific metadata."""
    with pq.ParquetFile(generated) as current, pq.ParquetFile(reference) as baseline:
        rows = current.metadata.num_rows
        if rows != baseline.metadata.num_rows or not current.schema_arrow.equals(baseline.schema_arrow):
            raise ValueError(f"Schema or row count differs: {generated.name}")
        offset = 0
        for left, right in zip_longest(current.iter_batches(batch_size=16_384),
                                       baseline.iter_batches(batch_size=16_384)):
            if left is None or right is None or not left.equals(right):
                raise ValueError(f"Values differ: {generated.name} near row {offset + 1:,}")
            offset += left.num_rows
    return {"rows": rows, "sha256": sha256(generated), "reference_sha256": sha256(reference)}



VERIFICATION = MANIFEST

verify_output = verify
