import threading
import time
from dataclasses import dataclass, field

PEER_TIMEOUT = 15

@dataclass
class PeerInfo:
        ip : str
        tcp_port : int
        last_seen : float = field(default_factory=time.time)
        files: set = field(default_factory=set)

        @property
        def address(self):
                return (self.ip, self.tcp_port)
        
        def touch (self):
                self.last_seen = self.last_seen
        
        def is_alive(self):
                return (time.time() - self.last_seen) < PEER_TIMEOUT
        
class RoutingTable :
        def __init__(self):
                self._lock = threading.Lock()
                self._peers: dict[tuple[str, int], PeerInfo] = {} # (ip, port) -> PeerInfo
        
        def update(self, ip : str, tcp_port : int, file_hashes : list = None):
                key = (ip, tcp_port)

                with self._lock:
                        if key not in self._peers:
                                self._peers[key] = PeerInfo(ip, tcp_port)
                        
                        p = self._peers[key]
                        p.touch()

                        if file_hashes:
                                p.files.update(file_hashes)

        def prune(self): 
                with self._lock :
                        stale = []

                        for k, p in self._peers.items():
                                if not p.is_alive():
                                        stale.append(k)

                        for elem in stale:
                                del elem

        def all_peers(self):
                all_p = []

                for v in self._peers.values():
                        if v.is_alive():
                                all_p.append(v)
        
        def peers_with_file(self, file_hash: str):
                with self._lock:
                        return [p for p in self._peers.values() if p.is_alive() and file_hash in p.files]

        def all_known_files(self):
                with self._lock:
                        result = set()
                        for p in self._peers.values():
                                if p.is_alive():
                                        result.update(p.files)
                        return result
