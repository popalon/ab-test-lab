"""Transfer only public synthetic evidence through the approved log reader."""

import base64
import hashlib
import json
import sys
from pathlib import Path


def main() -> None:
    root = Path(sys.argv[1])
    count = 0
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        allowed = path.suffix == ".png" or rel.parts[0] == "_source"
        allowed |= str(rel) in {
            "results.json",
            "capture-manifest.json",
            "environment.txt",
            "failure-dom.txt",
        }
        if not allowed:
            continue
        data = path.read_bytes()
        print(
            "PORTFOLIO_FILE "
            + json.dumps(
                {
                    "path": str(rel),
                    "size": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
            )
        )
        encoded = base64.b64encode(data).decode("ascii")
        for start in range(0, len(encoded), 6000):
            print("PORTFOLIO_CHUNK " + encoded[start : start + 6000])
        print("PORTFOLIO_END")
        count += 1
    print("PORTFOLIO_EXPORT_COUNT", count)


if __name__ == "__main__":
    main()
