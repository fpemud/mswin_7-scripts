#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import glob
import mrget
import pathlib
import subprocess


selfDir = os.path.dirname(os.path.realpath(__file__))

repo = "vimproved-overlay"
url = mrget.target_urls("mirror://github.com/gentoo-mirror/vimproved", protocols=["http", "https", "ftp"], max_count=3)[0]
subprocess.check_call(["git", "clone", url, repo)

preEnableDir = os.path.join(selfDir, "..", "data", "pre-enable")
fullfnSet = set()
for fn in os.listdir(os.path.join(selfDir, repo, "games-vn")):
    fullfn = os.path.join(preEnableDir, fn + ".new_package")
    with open(fullfn, "w") as f:
        f.write("[main]\n")
        f.write("name = vimproved\n")
        f.write("package = gamnes-vn/%s\n" % (fn))
    fullfnSet.add(fullfn)

for fullfn in glob.glob(os.path.join(preEnableDir, "*")):
    if "package = gamnes-vn" in pathlib.Path(fullfn).read_text() and fullfn not in fullfnSet:
        os.unlink(fullfn)
