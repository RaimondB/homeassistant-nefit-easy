"""Nefit/Bosch Easy boiler display-code -> human status.

English code map adapted from the ksya/ha-nefiteasy integration (MIT,
Copyright (c) 2021 @ksya, https://github.com/ksya/ha-nefiteasy; see LICENSE),
extended with an ok/fault classification so a single "boiler problem"
binary sensor and a friendly status sensor can both be derived from the
appliance display code. Unmapped codes -> unknown (status falls back to
the raw code; problem is unknown rather than asserted).
"""

from __future__ import annotations

# code -> (message, is_fault)
_CODES: dict[str, tuple[str, bool]] = {
    "-H": ("Central heating active", False),
    "=H": ("Hot water active", False),
    "0C": ("System starting", False),
    "0L": ("System starting", False),
    "0U": ("System starting", False),
    "0E": ("System waiting", False),
    "0H": ("System standby", False),
    "rE": ("System restarting", False),
    # 0A/0Y are the anti-short-cycle program ("antipendelprogramma"), an operating
    # state, not a fault: after reaching its flow temperature the boiler is held off
    # for a while so it does not switch on and off constantly — typically because the
    # heat could not be taken up fast enough (closed radiator valves, low flow). On a
    # real install they came 33x in 10 days, each for 1-2 min, all with cause code 0,
    # and each flipped the "boiler problem" sensor on. A non-zero cause code still
    # makes it a fault (see is_fault).
    "0A": ("Waiting — anti-short-cycle program", False),
    "0Y": ("Waiting — anti-short-cycle program", False),
    "2E": ("Boiler water pressure too low", True),
    "H07": ("Boiler water pressure too low", True),
    "2F": ("Sensors measured an abnormal temperature", True),
    "2L": ("Sensors measured an abnormal temperature", True),
    "2P": ("Sensors measured an abnormal temperature", True),
    "2U": ("Sensors measured an abnormal temperature", True),
    "4F": ("Sensors measured an abnormal temperature", True),
    "4L": ("Sensors measured an abnormal temperature", True),
    "6A": ("Burner does not ignite", True),
    "6C": ("Burner does not ignite", True),
}


def describe(display_code: str | None) -> str | None:
    """Friendly message, or the raw code if unmapped, or None if missing."""
    if not display_code:
        return None
    entry = _CODES.get(display_code)
    return entry[0] if entry else display_code


def _has_cause(cause_code: object) -> bool:
    """Whether a cause code is set (non-zero / non-empty)."""
    if cause_code in (None, "", 0, "0"):
        return False
    return str(cause_code).strip() not in ("", "0")


def is_fault(display_code: str | None, cause_code: object = None) -> bool | None:
    """Whether the boiler reports a problem.

    True=fault, False=ok, None=unknown. The display code decides when it is
    known: an operating state (0H, -H, =H, 0A, 0Y, ...) is not a fault
    whatever the cause code says, and a known fault code is a fault.

    The cause code only decides for display codes not in the table: there a
    non-zero cause flags a fault. It can't decide for known operating states:
    older boilers report cause 0 in normal operation, but EMS2 boilers such
    as the Nefit TrendLine report their state in it (0H + 203 = standby,
    200-208 for normal operation), which flagged a problem whenever they
    were idle (issue #62).
    """
    entry = _CODES.get(display_code or "")
    if entry is not None:
        return entry[1]
    if _has_cause(cause_code):
        return True
    # Unknown display code with no cause: explicit "0" cause -> OK,
    # otherwise we genuinely don't know.
    if cause_code in (0, "0"):
        return False
    return None
