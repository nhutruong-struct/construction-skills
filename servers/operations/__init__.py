"""Explicit, trusted handler groups shared by the catalog and stdio runtime."""
from functools import lru_cache

from servers.operations import files, model, professional

GROUPS = (files, model, professional)


def definitions():
    for group in GROUPS:
        yield from group.definitions()


def collect(*groups):
    result = {}
    for group in groups:
        duplicate = result.keys() & group.keys()
        if duplicate:
            raise ValueError(f"DUPLICATE_HANDLER {sorted(duplicate)}")
        result.update(group)
    return result


@lru_cache(maxsize=1)
def local():
    return collect(*(group.handlers() for group in GROUPS))
