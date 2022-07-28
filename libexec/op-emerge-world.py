#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import sys
import monty.shutil
sys.path.append('/usr/lib64/fpemud-os-sysman')
from helper_pkg_merger import PkgMerger


PkgMerger().emergePkg("-uDN --with-bdeps=y @world")
PkgMerger().emergePkg("@preserved-rebuild")

# sometimes emerge leaves /var/tmp/portage behind
monty.shutil.remove("/var/tmp/portage")

print("")
