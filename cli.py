import sys
import shutil


BANNER = """
 ┌──────────────────────────────────────────────┐
 │   Mini-Torrent  •  Decentralized P2P Node    │
 │   Type 'help' for available commands         │
 └──────────────────────────────────────────────┘
"""


class CLI:
    def __init__(self, node):
        self.node = node

    def run(self):
        print(BANNER)
        while True:
            try:
                raw = input("\n[mini-torrent] > ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                self.node.stop()
                sys.exit(0)

            if not raw:
                continue

            parts, command = raw.split(), raw.split()[0].lower()
            args = parts[1:]

            if command in ("exit", "quit"):
                print("Goodbye.")
                self.node.stop()
                sys.exit(0)
            elif command == "help":
                self._help()
            elif command == "peers":
                self._peers()
            elif command == "files":
                self._files()
            elif command == "download":
                if not args:
                    print("Usage: download <full_sha256_hash>")
                else:
                    self.node.download(args[0])
            elif command == "status":
                self._status()
            elif command == "share":
                self.node._rescan()
            else:
                print(f"Unknown command '{command}'. Type 'help'.")

    def _help(self):
        print("""
  peers               — list discovered peers on the LAN
  files               — list all files in the swarm (full SHA-256 shown)
  download <hash>     — download a file by its full SHA-256 hash
  status              — show in-progress download progress
  share               — re-scan share directory for new local files
  exit / quit         — shut down
""")

    def _peers(self):
        peers = self.node.routing.all_peers()
        if not peers:
            print("  (no peers discovered yet — wait a few seconds)")
            return
        print(f"\n  {'IP Address':<20} {'TCP Port':<10} {'Files'}")
        print("  " + "─" * 44)
        for p in peers:
            print(f"  {p.ip:<20} {p.tcp_port:<10} {len(p.files)} file(s)")
        print(f"\n  {len(peers)} active peer(s)")

    def _files(self):
        local        = self.node._get_manifests()
        swarm_hashes = self.node.routing.all_known_files()
        all_hashes   = set(local.keys()) | swarm_hashes

        if not all_hashes:
            print("  (no files known yet — wait for peer discovery)")
            return

        print(f"\n  {'SHA-256 Hash':<66} {'Name':<28} Source")
        print("  " + "─" * 100)
        for h in sorted(all_hashes):
            if h in local:
                name   = local[h]["file_name"]
                size   = local[h]["file_size"]
                source = "local"
                size_s = f"  {_human(size)}"
            else:
                name   = "(download to reveal)"
                source = "swarm"
                size_s = ""
            print(f"  {h:<66} {name:<28} {source}{size_s}")

        print(f"\n  {len(all_hashes)} file(s) known")

    def _status(self):
        states = self.node.downloader.all_states()
        if not states:
            print("  (no active downloads)")
            return
        for s in states:
            pct    = s.progress * 100
            done   = sum(s.have)
            total  = s.num_chunks
            filled = int(40 * s.progress)
            bar    = "█" * filled + "░" * (40 - filled)
            print(f"\n  {s.meta['file_name']}")
            print(f"  [{bar}] {pct:5.1f}%  ({done}/{total} chunks)")


def _human(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"
