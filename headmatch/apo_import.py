"""Parse Equalizer APO parametric EQ presets into PEQBand lists."""
from __future__ import annotations

import re
from pathlib import Path
from typing import List, Tuple

from .peq import PEQBand


_APO_FILTER_RE = re.compile(
    r'Filter\s+\d+:\s+ON\s+(\w+)\s+'
    r'Fc\s+([\d.]+)\s*Hz\s+'
    r'Gain\s+([-+]?(?:\d+\.?\d*|\.\d+))\s*dB\s+'
    r'Q\s+([\d.]+)',
    re.IGNORECASE,
)

_APO_TYPE_MAP = {
    'PK': 'peaking',
    'PEQ': 'peaking',
    'PEAKING': 'peaking',
    'LS': 'lowshelf',
    'LOWSHELF': 'lowshelf',
    'LSC': 'lowshelf',
    'HS': 'highshelf',
    'HIGHSHELF': 'highshelf',
    'HSC': 'highshelf',
}


def _shelf_q_to_slope(q: float, gain_db: float) -> float:
    """Invert PEQBand.shelf_q within the supported RBJ slope range [0.1, 1]."""
    q2 = q * q
    if q2 == 0.0:
        return 0.1
    if q2 >= 0.5:  # Q = 1/sqrt(2) at S = 1, regardless of gain.
        return 1.0

    # A + 1/A is symmetric in gain. Use A <= 1 to avoid overflow.
    a = 10.0 ** (-abs(gain_db) / 40.0) if abs(gain_db) > 0.01 else 1.0
    inv_factor = a / (1.0 + a * a)  # 1 / (A + 1/A)
    return max(0.1, q2 / (q2 + (1.0 - 2.0 * q2) * inv_factor))


def parse_apo_parametric(text: str) -> Tuple[List[PEQBand], List[PEQBand]]:
    """Parse an Equalizer APO parametric preset into (left_bands, right_bands).

    If the preset has per-channel sections (Channel: L / Channel: R), bands are
    split accordingly. If no channel markers are found, all bands are returned
    in both lists (mono preset applied to both channels).
    """
    lines = text.splitlines()
    left: List[PEQBand] = []
    right: List[PEQBand] = []
    current_channel = 'both'

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith(';'):
            continue

        # Channel marker
        channel_match = re.match(r'Channel:\s*(\w+)', stripped, re.IGNORECASE)
        if channel_match:
            ch = channel_match.group(1).upper()
            if ch in ('L', 'LEFT', '1'):
                current_channel = 'left'
            elif ch in ('R', 'RIGHT', '2'):
                current_channel = 'right'
            else:
                current_channel = 'both'
            continue

        # Filter line
        m = _APO_FILTER_RE.search(stripped)
        if not m:
            continue

        kind_raw = m.group(1).upper()
        kind = _APO_TYPE_MAP.get(kind_raw)
        if kind is None:
            continue

        gain_db = float(m.group(3))
        q_val = float(m.group(4))
        band = PEQBand(
            kind=kind,  # type: ignore[arg-type]
            freq=float(m.group(2)),
            gain_db=gain_db,
            q=q_val,
            slope=_shelf_q_to_slope(q_val, gain_db) if kind in ("lowshelf", "highshelf") else None,
        )

        if current_channel == 'left':
            left.append(band)
        elif current_channel == 'right':
            right.append(band)
        else:
            left.append(band)
            right.append(band)

    return left, right


def load_apo_preset(path: str | Path) -> Tuple[List[PEQBand], List[PEQBand]]:
    """Load an Equalizer APO .txt preset file."""
    return parse_apo_parametric(Path(path).read_text(encoding="utf-8"))
