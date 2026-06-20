import socket
import struct
import threading
from pathlib import Path

import protocol
import manifest as mf


class TCPServer:
        def __init__(self, tcp_port: int, share_dir, get_manifests):
                self.tcp_port      = tcp_port
                self.share_dir     = Path(share_dir)
                self.get_manifests = get_manifests
                self._stop         = threading.Event()
                self._sock         = None

        def start(self):
                threading.Thread(target=self._accept_loop, daemon=True, name="TCPServer").start()

        def stop(self):
                self._stop.set()
                if self._sock:
                        try:
                                self._sock.close()
                        except OSError:
                                pass
        
        def _accept_loop(self):
                self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                try:
                        self._sock.bind(("0.0.0.0", self.tcp_port))
                        self._sock.listen(32)
                        print(f"[server] Listening on TCP port {self.tcp_port}")
                except OSError as e:
                        print(f"[server] Failed to bind port {self.tcp_port}: {e}")
                        return
        
                while not self._stop.is_set():
                        try:
                                self._sock.settimeout(1.0)
                                conn, addr = self._sock.accept()
                        except socket.timeout:
                                continue
                        except OSError:
                                break
                        threading.Thread(
                                target=self._handle,
                                args=(conn, addr),
                                daemon=True,
                        ).start()

        def _handle(self, conn: socket.socket, addr: tuple):
                try:
                        with conn:
                                msg_id, payload = protocol.recv_message(conn)
                                if msg_id != protocol.MSG_HANDSHAKE or len(payload) != protocol.SHA256_SIZE:
                                        return
                
                                file_hash  = payload.hex()
                                manifests  = self.get_manifests()
                                if file_hash not in manifests:
                                        return
                
                                meta       = manifests[file_hash]
                                num_chunks = meta["num_chunks"]
                                file_path  = self.share_dir / meta["file_name"]
                                conn.sendall(protocol.build_meta(meta))
                
                                have = [True] * num_chunks
                                conn.sendall(protocol.build_bitfield(protocol.make_bitfield_bytes(have)))
                
                                # 4. Serve chunk requests
                                while not self._stop.is_set():
                                        msg_id, payload = protocol.recv_message(conn)
                                        if msg_id != protocol.MSG_REQUEST:
                                                break
                                        chunk_idx  = struct.unpack(">I", payload)[0]
                                        if chunk_idx >= num_chunks:
                                                break
                                        chunk_data = mf.read_chunk(file_path, chunk_idx)
                                        conn.sendall(protocol.build_piece(chunk_data))
                        
                except (ConnectionError, OSError):
                        pass
                except Exception as e:
                        print(f"[server] Error handling {addr}: {e}")
