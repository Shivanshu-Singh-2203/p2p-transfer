
import json
import socket
import struct
import threading
from dataclasses import dataclass, field
from pathlib import Path

import protocol
import manifest as mf
from routing import PeerInfo


@dataclass
class DownloadState:
    file_hash:  str
    meta:       dict
    have:       list
    pending:    list
    _lock:      threading.Lock = field(default_factory=threading.Lock, repr=False)
    done_event: threading.Event = field(default_factory=threading.Event, repr=False)

    @property
    def num_chunks(self):
        return self.meta["num_chunks"]

    @property
    def progress(self):
        return sum(self.have) / max(self.num_chunks, 1)

    def claim_next(self):
        with self._lock:
            return self.pending.pop(0) if self.pending else None

    def mark_done(self, idx: int):
        with self._lock:
            self.have[idx] = True
            if all(self.have):
                self.done_event.set()

    def requeue(self, idx: int):
        with self._lock:
            if not self.have[idx] and idx not in self.pending:
                self.pending.append(idx)


class DownloadManager:
    def __init__(self, share_dir):
        self.share_dir = Path(share_dir)
        self._active   = {}   
        self._lock     = threading.Lock()

    def start_download(self, file_hash: str, peers: list, on_complete=None):
        with self._lock:
            if file_hash in self._active:
                print(f"[downloader] Already downloading this file.")
                return None

        meta = self._fetch_meta(file_hash, peers)
        if not meta:
            print("[downloader] Could not fetch file metadata from any peer.")
            return None

        num_chunks = meta["num_chunks"]
        
        safe_name = Path(meta.get("file_name", "unknown")).name 
        print(f"[downloader] Starting '{safe_name}' — "
              f"{num_chunks} chunk(s) × 256 KB from {len(peers)} peer(s)")

        state = DownloadState(
            file_hash = file_hash,
            meta      = meta,
            have      = [False] * num_chunks,
            pending   = list(range(num_chunks)),
        )

        with self._lock:
            self._active[file_hash] = state

        for peer in peers:
            threading.Thread(
                target=self._worker,
                args=(state, peer),
                daemon=True,
                name=f"DL-{peer.ip}:{peer.tcp_port}",
            ).start()

        threading.Thread(
            target=self._watcher,
            args=(state, on_complete),
            daemon=True,
        ).start()

        return state

    def get_state(self, file_hash: str):
        with self._lock:
            return self._active.get(file_hash)

    def all_states(self):
        with self._lock:
            return list(self._active.values())

    def _fetch_meta(self, file_hash: str, peers: list):
        for peer in peers:
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(10)
                sock.connect(peer.address)

                sock.sendall(protocol.build_handshake(bytes.fromhex(file_hash)))

                msg_id, payload = protocol.recv_message(sock)
                if msg_id != protocol.MSG_META:
                    sock.close()
                    continue

                meta = json.loads(payload.decode())
                sock.close()
                return meta

            except Exception as e:
                print(f"[downloader] Meta fetch from {peer.ip}:{peer.tcp_port} failed: {e}")
                continue

        return None

    def _worker(self, state: DownloadState, peer: PeerInfo):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(30)
            sock.connect(peer.address)
        except Exception as e:
            print(f"[downloader] Cannot connect to {peer.ip}:{peer.tcp_port}: {e}")
            return

        try:
            with sock:
                sock.sendall(protocol.build_handshake(bytes.fromhex(state.file_hash)))

                msg_id, _ = protocol.recv_message(sock)
                if msg_id != protocol.MSG_META:
                    return

                msg_id, bf_payload = protocol.recv_message(sock)
                if msg_id != protocol.MSG_BITFIELD:
                    return
                peer_have = protocol.parse_bitfield(bf_payload, state.num_chunks)

                while True:
                    idx = state.claim_next()
                    if idx is None:
                        break

                    if not peer_have[idx]:
                        state.requeue(idx)
                        continue

                    sock.sendall(protocol.build_request(idx))
                    msg_id, chunk_data = protocol.recv_message(sock)
                    if msg_id != protocol.MSG_PIECE:
                        state.requeue(idx)
                        break

                    expected = state.meta["chunk_hashes"][idx]
                    if not mf.verify_chunk(chunk_data, expected):
                        print(f"[downloader] Chunk {idx} integrity check FAILED from {peer.ip} — requeueing")
                        state.requeue(idx)
                        continue

                    safe_name = Path(state.meta.get("file_name", state.file_hash)).name
                    if not safe_name or safe_name in ('.', '..'):
                        safe_name = state.file_hash

                    out_path = self.share_dir / safe_name
                    mf.write_chunk(out_path, idx, chunk_data)
                    state.mark_done(idx)

        except (ConnectionError, OSError) as e:
            print(f"[downloader] Lost connection to {peer.ip}: {e}")

    def _watcher(self, state: DownloadState, on_complete):
        state.done_event.wait()
        
        safe_name = Path(state.meta.get("file_name", state.file_hash)).name
        out_path = self.share_dir / safe_name
        
        print(f"\n[*] Validating full file signature for '{safe_name}'...")
        
        try:
            final_manifest = mf.build_manifest(out_path)
            if final_manifest["file_hash"] != state.file_hash:
                print(f"\n[!] CRITICAL ALERT: File '{safe_name}' failed total integrity check!")
                print("[!] The peer fed us malicious chunk hashes. Deleting tampered file.")
                out_path.unlink(missing_ok=True)
            else:
                print(f"\n[✓] Download & verification complete: {safe_name}")
        except Exception as e:
             print(f"\n[!] Error during final file verification: {e}")

        with self._lock:
            self._active.pop(state.file_hash, None)
        if on_complete:
            on_complete(state.file_hash)
