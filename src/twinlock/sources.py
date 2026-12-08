"""Load every source the user gives (captures and probe files) into one inventory."""

from pathlib import Path

from twinlock.adapters.capture.files import CaptureError
from twinlock.adapters.probe.output import ProbeFileError, from_json
from twinlock.core.inventory import Inventory
from twinlock.scan import scan


class SourceError(ValueError):
    pass


def load(paths: list[Path]) -> Inventory:
    inventory = Inventory()
    for path in paths:
        try:
            if path.suffix.lower() == ".json":
                inventory.add_probe(path.name, from_json(path.read_text(encoding="utf-8")))
            else:
                inventory.add_scan(path.name, scan(path).results)
        except (OSError, CaptureError, ProbeFileError, UnicodeDecodeError) as err:
            raise SourceError(f"{path}: {err}") from err
    return inventory
