#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
from stage4_gentoo import Stage4Gentoo
from stage4_mswin import Stage4WinXp
from stage4_mswin import Stage4Win7


class NewHost:

    def __init__(self, targetOs, hostname, devOrIp, tmpDir, **kwargs):
        if targetOs == "gentoo":
            self._targetOs = Stage4Gentoo(kwargs["cloudOverlayDb"])
        elif targetOs == "mswin-xp":
            self._targetOs = Stage4WinXp(None)
        elif targetOs == "mswin-7":
            self._targetOs = Stage4Win7(None)
        elif targetOs == "mswin-10":
            assert False
        elif targetOs == "lineage-12":
            assert False
        else:
            assert False

        self._hostname = hostname
        self._devOrIp = devOrIp
        self._tmpDir = tmpDir

        self._arch = None

    def probeTarget(self):
        pass

    def downloadFiles(self):
        self._targetOs.downloadFiles(p)

    def build(self):
        workDir = os.path.join(self._tmpDir, "stage4")
        if isinstance(self._targetOs, Stage4Gentoo):
            self._targetOs.build(self._arch, workDir, p)
        elif isinstance(self._targetOs, Stage4WinXp):
            self._targetOs.build(workDir, p)
        elif isinstance(self._targetOs, Stage4Win7):
            self._targetOs.build(workDir, p)
        else:
            assert False

    def flush(self):
        if isinstance(self._targetOs, Stage4Gentoo):
            pass
        elif isinstance(self._targetOs, Stage4WinXp):
            pass
        elif isinstance(self._targetOs, Stage4Win7):
            pass
        else:
            assert False
