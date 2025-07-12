#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import re
import sys
import mrget
import strict_hwcfg
sys.path.append('/usr/lib64/fpemud-os-sysman')
from fm_util import Util
from fm_param import FmConst
from helper_pkg_warehouse import PkgMerger


mrget.init(system_or_user=True)

# get all installed packages with version "-9999"
pkgList = []
for pkgAtom in Util.portageGetInstalledPkgAtomList(FmConst.portageDbDir):
    m = re.fullmatch(r'(.*/.*)-9999+', pkgAtom)       # 9999 or more
    if m is not None:
        pkgList.append(m.group(1))

# emerge package
PkgMerger(strict_hwcfg.probe()).doEmerge("-1 --keep-going %s" % (" ".join(pkgList)))
