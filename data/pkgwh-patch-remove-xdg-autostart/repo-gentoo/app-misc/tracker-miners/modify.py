#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import glob
import pathlib

try:
    for fn in glob.glob("*.ebuild"):
        buf = pathlib.Path(fn).read_text()
        buf += "\n"
        buf += "src_install() {\n"
        buf += "        meson_src_install\n"
        buf += "        rm -rf ${D}/etc\n"
        buf += "}\n"

        # do insert
        with open(fn, "w") as f:
            f.write(buf)
except ValueError:
    print("outdated")
