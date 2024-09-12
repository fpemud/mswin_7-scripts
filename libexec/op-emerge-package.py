#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import sys
import subprocess
import strict_hwcfg
sys.path.append('/usr/lib64/fpemud-os-sysman')
from fm_util import FmUtil
from fm_param import FmConst
from helper_pkg_warehouse import PkgMerger


pkgName = sys.argv[1]
tmpOp = {"1": True, "0": False}[sys.argv[2]]

if not tmpOp and FmUtil.portageIsPkgInstalled(pkgName):
    print("The specified package is already installed.")
else:
    PkgMerger(strict_hwcfg.probe()).doEmerge("-1 -uDN --with-bdeps=y %s" % (pkgName))
    if not tmpOp:
        # doEmerge() only accepts "-1", so we need to update world file manually
        subprocess.check_call(["emerge", "-q", "--noreplace", packageName])
