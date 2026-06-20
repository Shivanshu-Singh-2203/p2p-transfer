import argparse
import sys
from node import MiniTorrentNode


def main():
    parser = argparse.ArgumentParser(description="Mini-Torrent: Decentralized P2P Node")
    parser.add_argument("--port",      type=int, default=9001,        help="TCP port (default: 9001)")
    parser.add_argument("--udp-port",  type=int, default=9000,        help="UDP discovery port (default: 9000)")
    parser.add_argument("--share-dir", type=str, default="./downloads", help="Directory to share files from")
    args = parser.parse_args()

    node = MiniTorrentNode(
        tcp_port  = args.port,
        udp_port  = args.udp_port,
        share_dir = args.share_dir,
    )
    try:
        node.start()
    except KeyboardInterrupt:
        print("\n[*] Shutting down...")
        node.stop()
        sys.exit(0)


if __name__ == "__main__":
    main()
