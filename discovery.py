import json
import socket
import threading
from routing import RoutingTable

BROADCAST_INTERVAL = 3
BEACON_MAX_BYTES   = 65535


class DiscoveryService:
    def __init__(self, tcp_port: int, udp_port: int, routing: RoutingTable, get_local_files):
        self.tcp_port        = tcp_port
        self.udp_port        = udp_port
        self.routing         = routing
        self.get_local_files = get_local_files
        self._stop           = threading.Event()

    def start(self):
        for fn in (self._broadcaster, self._listener, self._pruner):
            t = threading.Thread(target=fn, daemon=True, name=fn.__name__)
            t.start()

    def stop(self):
        self._stop.set()

    def _broadcaster(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        while not self._stop.is_set():
            beacon = json.dumps({
                "tcp_port": self.tcp_port,
                "files":    self.get_local_files(),
            }).encode()
            try:
                sock.sendto(beacon, ("255.255.255.255", self.udp_port))
            except OSError as e:
                print(f"[discovery] Broadcast error: {e}")
            self._stop.wait(BROADCAST_INTERVAL)
        sock.close()

    def _listener(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(1.0)
        try:
            sock.bind(("", self.udp_port))
        except OSError as e:
            print(f"[discovery] Cannot bind UDP {self.udp_port}: {e}")
            return

        my_ip = self._my_ip()

        while not self._stop.is_set():
            try:
                data, addr = sock.recvfrom(BEACON_MAX_BYTES)
            except socket.timeout:
                continue
            except OSError:
                break

            try:
                beacon   = json.loads(data.decode())
                peer_ip  = addr[0]
                tcp_port = int(beacon["tcp_port"])
                files    = beacon.get("files", [])
            except Exception:
                continue

            if peer_ip == my_ip and tcp_port == self.tcp_port:
                continue
            if peer_ip in ("127.0.0.1", "localhost") and tcp_port == self.tcp_port:
                continue

            self.routing.update(peer_ip, tcp_port, files)

        sock.close()

    def _pruner(self):
        while not self._stop.is_set():
            self._stop.wait(BROADCAST_INTERVAL * 2)
            self.routing.prune()

    @staticmethod
    def _my_ip():
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except OSError:
            return "127.0.0.1"
