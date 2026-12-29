"""Read exactly the first 1 MiB of the selected CERN ROOT file via XRootD.

The payload is not saved. A compact JSON audit record is printed to stdout.
"""

from __future__ import annotations

import hashlib
import json
import platform
import sys
import time

try:
    import XRootD
    from XRootD import client
except ImportError as exc:
    print(
        json.dumps(
            {
                "status": "dependency_missing",
                "error": str(exc),
                "required_package": "python3-xrootd",
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    raise SystemExit(2) from exc


URL = (
    "root://eospublic.cern.ch//eos/opendata/cms/derived-data/"
    "AOD2NanoAODOutreachTool/ForHiggsTo4Leptons/"
    "SMHiggsToZZTo4L.root"
)
REQUEST_BYTES = 1_048_576


def fail(stage: str, status: object, started: float) -> None:
    print(
        json.dumps(
            {
                "status": "failed",
                "stage": stage,
                "url": URL,
                "requested_offset": 0,
                "requested_bytes": REQUEST_BYTES,
                "elapsed_seconds": round(time.perf_counter() - started, 6),
                "xrootd_status": str(status),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    raise SystemExit(1)


def main() -> None:
    started = time.perf_counter()
    remote = client.File()

    open_status, _ = remote.open(URL)
    if not open_status.ok:
        fail("open", open_status, started)

    try:
        read_status, payload = remote.read(0, REQUEST_BYTES)
        if not read_status.ok:
            fail("read", read_status, started)

        returned_bytes = len(payload)
        if returned_bytes > REQUEST_BYTES:
            fail("size_guard", f"returned {returned_bytes} bytes", started)

        result = {
            "status": "success",
            "protocol": "XRootD",
            "url": URL,
            "requested_offset": 0,
            "requested_bytes": REQUEST_BYTES,
            "returned_bytes": returned_bytes,
            "sha256": hashlib.sha256(payload).hexdigest().upper(),
            "first_4_bytes_ascii": bytes(payload[:4]).decode("ascii", errors="replace"),
            "first_4_bytes_hex": bytes(payload[:4]).hex().upper(),
            "root_signature_ok": bytes(payload[:4]) == b"root",
            "elapsed_seconds": round(time.perf_counter() - started, 6),
            "python": platform.python_version(),
            "xrootd_python": getattr(XRootD, "__version__", "unknown"),
            "payload_saved": False,
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
    finally:
        remote.close()


if __name__ == "__main__":
    main()
