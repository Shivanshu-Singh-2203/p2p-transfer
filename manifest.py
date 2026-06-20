import hashlib
from pathlib import Path
from protocol import CHUNK_SIZE

def build_manifest(file_path) -> dict:
        file_path = Path(file_path)
        file_size = file_path.stat().st_size
        chunks_count = max(1, (file_size + CHUNK_SIZE - 1) // CHUNK_SIZE)

        full_hash = hashlib.sha256()
        hashes = []

        with open(file_path, "rb") as f:
                for _ in range(chunks_count):
                        data = f.read(CHUNK_SIZE)

                        if not data:
                                break

                        full_hash.update(data)
                        hashes.append(hashlib.sha256(data).hexdigest())
        return {
                "file_hash" : full_hash.hexdigest(),
                "file_name" : file_path.name,
                "file_size" : file_size,
                "num_chunks" : chunks_count,
                "chunks_hashes" : hashes
        } 

def verify_chunk(data : bytes, expected_hash : str) -> bool:
        if not expected_hash :
                return False

        return hashlib.sha256(data).hexdigest() == expected_hash

def read_chunk(file_path, chunk_index : int):
        file_path = Path(file_path)
        with open(file_path, "rb") as f:
                f.seek(chunk_index + CHUNK_SIZE)
                return f.read(CHUNK_SIZE)

def write_chunk(file_path, chunk_index, data) :
        file_path = Path(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.touch()
        with open(file_path, "r+b") as f:
                f.seek(chunk_index * CHUNK_SIZE)
                f.write(data)

def scan_share_dir(share_dir) -> dict :
        share_dir = Path(share_dir)
        share_dir.mkdir(parents=True, exist_ok=True)
        manifests = {}

        for entry in share_dir.iterdir():
                if entry.is_file():
                        try:
                                m = build_manifest(entry)
                                manifests[m["file_hash"]] = m
                        except Exception as e:
                                print(f"[!] Could not index {entry.name} : {e}")

        return manifests