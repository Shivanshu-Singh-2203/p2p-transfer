import struct
import socket
import json

MSG_HANDSHAKE = 0x01
MSG_META      = 0x02
MSG_BITFIELD  = 0x03
MSG_REQUEST   = 0x04
MSG_PIECE     = 0x05

CHUNK_SIZE  = 256 * 1024   # 256 KB
HEADER_SIZE = 5            # 4-byte length + 1-byte msg_id
SHA256_SIZE = 32

MAX_PAYLOAD_SIZE = CHUNK_SIZE + (1024 * 64) 

def build_handshake(file_hash: bytes) -> bytes:
        assert len(file_hash) == SHA256_SIZE
        return _frame(MSG_HANDSHAKE, file_hash)

def build_meta(manifest: dict) -> bytes:
        payload = json.dumps(manifest).encode()
        return _frame(MSG_META, payload)

def build_bitfield(bitfield: bytearray) -> bytes:
        return _frame(MSG_BITFIELD, bytes(bitfield))

def build_request(chunk_index: int) -> bytes:
        return _frame(MSG_REQUEST, struct.pack(">I", chunk_index))

def build_piece(chunk_data: bytes) -> bytes:
        return _frame(MSG_PIECE, chunk_data)

def _frame(msg_id: int, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + bytes([msg_id]) + payload

def recv_message(sock: socket.socket):
        header      = _recv_exact(sock, HEADER_SIZE)
        payload_len = struct.unpack(">I", header[:4])[0]       
        if payload_len > MAX_PAYLOAD_SIZE:
                raise ValueError(f"Payload size {payload_len} exceeds maximum allowed {MAX_PAYLOAD_SIZE}")

        msg_id      = header[4]
        payload     = _recv_exact(sock, payload_len)
        return msg_id, payload

def _recv_exact(sock: socket.socket, n: int) -> bytes:
        buf = b""
        while len(buf) < n:
                chunk = sock.recv(n - len(buf))
                if not chunk:
                        raise ConnectionError("Socket closed before full message received")
                buf += chunk
        return buf

def make_bitfield_bytes(have: list) -> bytearray:
        num_bytes = (len(have) + 7) // 8
        result = bytearray(num_bytes)
        for i, has_chunk in enumerate(have):
                if has_chunk:
                        result[i // 8] |= (1 << (7 - (i % 8)))
        return result

def parse_bitfield(payload: bytes, num_chunks: int) -> list:
        bits = []
        for byte in payload:
                for i in range(7, -1, -1):
                        bits.append(bool(byte & (1 << i)))
        return bits[:num_chunks]
