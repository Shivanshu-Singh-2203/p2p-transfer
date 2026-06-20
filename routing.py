"""
routing.py - Thread-safe peer routing table with heartbeat pruning.
"""

import threading
import time
from dataclasses import dataclass, field

PEER_TIMEOUT = 15


@dataclass
class PeerInfo:
    ip:        str
    tcp_port:  int
    last_seen: float = field(default_factory=time.time)
    files:     set   = field(default_factory=set)

    @property
    def address(self):
        return (self.ip, self.tcp_port)

    def touch(self):
        self.last_seen = time.time()

    def is_alive(self):
        return (time.time() - self.last_seen) < PEER_TIMEOUT


class RoutingTable:
    def __init__(self):
        self._lock  = threading.Lock()
        self._peers = {}   # (ip, port) → PeerInfo

    def update(self, ip: str, tcp_port: int, file_hashes: list = None):
        key = (ip, tcp_port)
        with self._lock:
            if key not in self._peers:
                self._peers[key] = PeerInfo(ip=ip, tcp_port=tcp_port)
            p = self._peers[key]
            p.touch()
            if file_hashes:
                p.files.update(file_hashes)

    def prune(self):
        with self._lock:
            stale = [k for k, p in self._peers.items() if not p.is_alive()]
            for k in stale:
                del self._peers[k]

    def all_peers(self):
        with self._lock:
            return [p for p in self._peers.values() if p.is_alive()]

    def peers_with_file(self, file_hash: str):
        with self._lock:
            return [p for p in self._peers.values()
                    if p.is_alive() and file_hash in p.files]

    def all_known_files(self):
        with self._lock:
            result = set()
            for p in self._peers.values():
                if p.is_alive():
                    result.update(p.files)
            return result
