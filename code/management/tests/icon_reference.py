"""Independent drawing reference from PR #188, comment 7712461953."""

import hashlib
import json

DESIGN_NAMES = """
i-overview i-studio i-test i-conv i-quality i-release i-channels i-status
i-phone i-search i-bell i-help i-sun i-moon
i-mic i-mic-off i-speaker i-chat i-send i-play i-stop
i-plus i-minus i-lock i-warn i-check i-x i-chev-r i-chev-d i-copy i-more i-flag i-bolt
i-handover i-clock i-shield i-branch i-filter i-sparkle i-eye i-history i-refresh
i-headset i-user i-fit i-list i-globe i-layers i-dataset i-bot i-judge i-sim
""".split()
DRAWINGS_SHA256 = (
    "4a81d4e18934a3d75fdb53e6c4ab8badfc045192c64a15bdc5fe93a7d4f5cf7f"  # pragma: allowlist secret
)


def assert_design_drawings(drawings):
    """Compare symbol ID -> ordered (element tag, XML attributes) with the original SVG."""
    assert set(drawings) == set(DESIGN_NAMES)
    encoded = json.dumps(drawings, sort_keys=True).encode()
    assert hashlib.sha256(encoded).hexdigest() == DRAWINGS_SHA256
