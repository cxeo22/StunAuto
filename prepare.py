import gzip
import hashlib
import shutil
from pathlib import Path

source=Path('stun_city/city.gz')
with gzip.open(source) as src, source.with_suffix('.mmdb').open('wb') as dst:
    shutil.copyfileobj(src,dst)
with source.with_suffix('.mmdb').open('rb') as db:
    assert hashlib.file_digest(db,'sha256').hexdigest() == 'dc396b232a99182db699de768ac8348556b8c6a4c7c5b2bd50620c521560a9dd'
