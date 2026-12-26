"""Exact and fuzzy placeholder restoration (FR-26..29)."""
import re

from ..detection.fusion import PRIORITY
from ..vault.vault import Vault

_LABELS = "|".join(label.replace("_", r"[\s_\-\\]*") for label in PRIORITY + ["CUSTOM"])
_OPEN, _CLOSE = r"(?:<<|\[\[|\{\{|&lt;|[<\[\{(])", r"(?:>>|\]\]|\}\}|&gt;|[>\]\})])"
PATTERN = re.compile(
    rf"(?i:{_OPEN}\s*(?P<label>{_LABELS})[\s_\-\\]*(?P<num>\d+)\s*{_CLOSE})"
    rf"|\b(?P<bare>(?:{'|'.join(PRIORITY + ['CUSTOM'])})_\d+)\b"
)


def restore(response: str, vault: Vault) -> tuple[str, list[str]]:
    unresolved: list[str] = []

    def replace(match: re.Match) -> str:
        if match["bare"]:
            placeholder = f"<{match['bare']}>"
        else:
            label = re.sub(r"[\s_\-\\]", "", match["label"]).upper()
            canonical = next(l for l in PRIORITY + ["CUSTOM"] if l.replace("_", "") == label)
            placeholder = f"<{canonical}_{int(match['num'])}>"
        value = vault.get(placeholder)
        if value is not None:
            return value
        if match.group().startswith("<"):
            unresolved.append(match.group())
        return match.group()

    return PATTERN.sub(replace, response), sorted(set(unresolved))
