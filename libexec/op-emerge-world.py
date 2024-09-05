#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import sys
import strict_hwcfg
sys.path.append('/usr/lib64/fpemud-os-sysman')
from helper_pkg_warehouse import PkgMerger


PkgMerger(strict_hwcfg.probe()).doEmerge("-1 -uDN --with-bdeps=y @world @preserved-rebuild")
print("")
