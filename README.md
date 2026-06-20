# Mini-Torrent

**A completely decentralized, chunk-based P2P file-sharing node built from scratch in Python.**

Mini-Torrent is an educational implementation of a BitTorrent-style protocol. It features dynamic peer discovery on local networks, concurrent multi-peer downloading, a custom binary wire protocol, and strict cryptographic file verification. It operates without any central tracking server.

## Key Features
* **Custom Binary Protocol:** Implements a strict, length-prefixed binary wire protocol over TCP with custom opcodes (`HANDSHAKE`, `META`, `BITFIELD`, `REQUEST`, `PIECE`).
* **Dynamic Peer Discovery:** Uses UDP broadcasts to automatically discover and maintain a thread-safe routing table of active peers on the LAN.
* **Concurrent Downloading:** Fetches multiple 256 KB file chunks in parallel from multiple peers simultaneously.
* **Cryptographic Integrity:** Validates every incoming chunk against a SHA-256 hash manifest to detect tampering, followed by a full-file signature verification upon completion.
* **Interactive CLI:** A built-in terminal interface for monitoring active downloads, discovering peers, and managing the swarm.

---

## Quick Start

### Prerequisites
* Python 3.8+
* No external dependencies (uses standard library `socket`, `threading`, `hashlib`, etc.)

### Running a Local Swarm
To test the network on a single machine, you can spin up two nodes pointing to different directories and ports.

**1. Start the First Node (The Seeder)**
Create a folder named `node1_data`, place a test file inside it, and start the node:
```bash
python main.py --port 9001 --share-dir ./node1_data
```

**2. Start the Second Node (The Leecher)**
Open a separate terminal, create an empty folder named `node2_data`, and start the second node:

```bash
python main.py --port 9002 --share-dir ./node2_data
```

### CLI Commands

Once the interactive terminal `[mini-torrent] >` starts, use the following commands:

* `peers` : View all discovered nodes on the network.
* `files` : View all available files across the swarm (displays SHA-256 hashes).
* `download <hash>` : Initiate a multi-peer download for a specific file.
* `status` : View the real-time progress bar of active downloads.
* `share` : Re-scan your local directory for newly added files to share.

---

## Security & Limitations

* **Do not use it on untrusted LAN.**
* **Patched Vulnerabilities:** This version includes strict payload size limits to prevent OOM memory exhaustion attacks, rigorous path sanitization to prevent Arbitrary File Write / Path Traversal (RCE) via spoofed metadata, and fail-closed SHA-256 integrity checks.
* **Unauthenticated Discovery:** The UDP discovery service currently accepts broadcasts blindly, making the routing table vulnerable to Eclipse attacks or spoofing.
* **Plaintext Transport:** TCP connections are currently sent in raw bytes without TLS. Traffic can be inspected or modified by a Man-in-the-Middle (though modified chunks will be caught and dropped by the SHA-256 verification layer).
* **LAN Focused:** Because it relies on UDP broadcasts (`255.255.255.255`), peer discovery works out-of-the-box on Local Area Networks. WAN communication requires manual port-forwarding and IP bootstrapping.

## Future Roadmap

* Implement TLS wrapping for all TCP sockets to encrypt traffic.
* Replace local UDP discovery with a Kademlia-based Distributed Hash Table (DHT) for global peer routing.
* Implement a Tit-for-Tat choking algorithm to penalize free-riders (leechers who don't upload).
