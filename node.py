
import threading
from pathlib import Path

import manifest as mf
from routing    import RoutingTable
from discovery  import DiscoveryService
from server     import TCPServer
from downloader import DownloadManager
from cli        import CLI


class MiniTorrentNode:
    def __init__(self, tcp_port: int, udp_port: int, share_dir: str):
        self.tcp_port  = tcp_port
        self.udp_port  = udp_port
        self.share_dir = Path(share_dir)

        self._manifests      = {}
        self._manifest_lock  = threading.Lock()

        self.routing    = RoutingTable()
        self.server     = TCPServer(
            tcp_port      = tcp_port,
            share_dir     = share_dir,
            get_manifests = self._get_manifests,
        )
        self.discovery  = DiscoveryService(
            tcp_port        = tcp_port,
            udp_port        = udp_port,
            routing         = self.routing,
            get_local_files = self._local_file_hashes,
        )
        self.downloader = DownloadManager(share_dir=share_dir)
        self.cli        = CLI(node=self)

    def start(self):
        print("=" * 56)
        print("  Mini-Torrent Node")
        print(f"  TCP port  : {self.tcp_port}")
        print(f"  UDP port  : {self.udp_port}")
        print(f"  Share dir : {self.share_dir.resolve()}")
        print("=" * 56)
        self._rescan()
        self.server.start()
        self.discovery.start()
        self.cli.run()

    def stop(self):
        self.discovery.stop()
        self.server.stop()


    def _rescan(self):
        fresh = mf.scan_share_dir(self.share_dir)
        with self._manifest_lock:
            self._manifests = fresh
        n = len(fresh)
        print(f"[node] Indexed {n} file{'s' if n != 1 else ''} in {self.share_dir}")

    def _get_manifests(self) -> dict:
        with self._manifest_lock:
            return dict(self._manifests)

    def _local_file_hashes(self) -> list:
        with self._manifest_lock:
            return list(self._manifests.keys())

    def download(self, file_hash: str) -> bool:
        with self._manifest_lock:
            if file_hash in self._manifests:
                print("[node] Already have this file.")
                return False

        peers = self.routing.peers_with_file(file_hash)
        if not peers:
            print("[node] No peers found with this file. Try 'peers' to check discovery.")
            return False

        self.downloader.start_download(
            file_hash   = file_hash,
            peers       = peers,
            on_complete = lambda h: self._rescan(),
        )
        return True
