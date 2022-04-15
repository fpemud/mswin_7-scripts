#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import glob
import pathlib

try:
    for fn in glob.glob("*.ebuild"):
        buf = pathlib.Path(fn).read_text()

        buf = buf.replace("~dev-python/attrs", ">=dev-python/attrs")
        buf = buf.replace("~dev-python/bcrypt", ">=dev-python/bcrypt")
        buf = buf.replace("~dev-python/cryptography", ">=dev-python/cryptography")
        buf = buf.replace("~dev-python/grpcio", ">=dev-python/grpcio")

        # save and generate manifest
        with open(fn, "w") as f:
            f.write(buf)
except ValueError:
    print("outdated")
