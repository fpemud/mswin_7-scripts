#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import sys
import strict_hwcfg
sys.path.append('/usr/lib64/fpemud-os-sysman')
from fm_param import FmConst
from helper_pkg_warehouse import PkgMerger

maintPkgSets = []
for fn in os.listdir(FmConst.portageCfgSetsDir):
    if fn.startswith("maint-"):
        maintPkgSets.append("@" + fn)

PkgMerger(strict_hwcfg.probe()).doEmerge("-1 -uDN --with-bdeps=y @world @preserved-rebuild %s" % (" ".join(maintPkgSets)))
print("")
