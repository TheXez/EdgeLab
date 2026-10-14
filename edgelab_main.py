"""EdgeLab.exe entry point.

The exe bundles Python, the libraries, and a fallback copy of EdgeLab's code. At startup it
prefers the code in the `app` folder next to the exe, so updates are just new files in
`app\\edgelab` (update.bat does this) followed by a restart: no rebuild needed.
"""
import importlib.abc
import re
import importlib.machinery
import multiprocessing
import os
import sys


ENGINE = 1   # bump when the bundled libraries change; updates declare MIN_ENGINE in edgelab/__init__.py


def _app_dir():
    base = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    return os.path.join(base, "app")


class _ExternalFirst(importlib.abc.MetaPathFinder):
    """Load `edgelab` and its submodules from app\\edgelab before the bundled copy."""
    def __init__(self, root):
        self.root = root

    def find_spec(self, name, path=None, target=None):
        if name != "edgelab" and not name.startswith("edgelab."):
            return None
        search = [self.root] if name == "edgelab" else path
        return importlib.machinery.PathFinder.find_spec(name, search)


def _install_external_code():
    app = _app_dir()
    init = os.path.join(app, "edgelab", "__init__.py")
    if not os.path.isfile(init):
        os.environ["EDGELAB_CODE"] = "bundled"
        return
    m = re.search(r"MIN_ENGINE\s*=\s*(\d+)", open(init, encoding="utf-8").read())
    if m and int(m.group(1)) > ENGINE:
        # this update needs libraries the exe doesn't have: keep running the bundled code
        os.environ["EDGELAB_CODE"] = "bundled"
        os.environ["EDGELAB_NEEDS_REBUILD"] = "1"
        return
    sys.meta_path.insert(0, _ExternalFirst(app))
    os.environ["EDGELAB_CODE"] = os.path.join(app, "edgelab")


def _bundle_hint():  # never called: tells PyInstaller to bundle stdlib modules future updates may use
    import asyncio, base64, bisect, calendar, collections, concurrent.futures, contextlib, copy, csv, dataclasses  # noqa
    import datetime, decimal, difflib, email, enum, fractions, functools, gzip, hashlib, heapq, hmac, html  # noqa
    import http.client, http.cookies, http.server, inspect, io, ipaddress, itertools, json, logging.handlers  # noqa
    import math, mimetypes, operator, pathlib, pickle, platform, pprint, queue, random, re, secrets, shutil  # noqa
    import socket, sqlite3, ssl, statistics, string, struct, subprocess, tempfile, textwrap, threading  # noqa
    import time, traceback, typing, unicodedata, urllib.parse, urllib.request, uuid, warnings, weakref  # noqa
    import webbrowser, xml.etree.ElementTree, zipfile, zlib, zoneinfo  # noqa


if __name__ == "__main__":
    multiprocessing.freeze_support()
    _install_external_code()
    from edgelab.cli import main
    main()
