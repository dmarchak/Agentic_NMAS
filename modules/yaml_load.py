"""yaml_load.py

The one way Mercury's code reads YAML (C2330): PyYAML's safe loader, in its libyaml form where
libyaml is installed.

Every Needs attention computation parsed every device's committed intent with PyYAML's
pure-Python loader (1.24 s of 1.32 s under the profiler on the host, 2026-11-03), and libyaml's
safe loader read the repository's own fixture YAML about 8 times faster with identical values.
`hostvars.from_yaml`, intent's one parser, moved to it first; every other read goes through
here too, so no call reaches the slow loader by habit (tests/test_yaml_load.py refuses a direct
`yaml.safe_load` or `yaml.load` outside this module, naming the one SafeLoader subclass kept
for its own reason).

Safe either way: both loaders build plain values only, and a Python tag is refused by both.
"""

import yaml


def loader():
    """libyaml's safe loader where it is installed, else PyYAML's own."""
    return getattr(yaml, "CSafeLoader", None) or yaml.SafeLoader


def safe_load(stream):
    """`yaml.safe_load`'s answer for *stream* (a string or an open file), read by `loader()`."""
    return yaml.load(stream, Loader=loader())  # noqa: S506 (a safe loader, always)
