#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import gstage4
import wstage4


class NewHost:

    def __init__(self, targetOs, hostname, devOrIp, tmpDir, **kwargs):
        if targetOs == "gentoo":
            # self._targetOs = __getStage4(FmConst.stage4GentooAmd64CacheDir, "amd64", gstage4.WorkDir)
            # self._targetOs = Stage4Gentoo(kwargs["cloudOverlayDb"])
            pass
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
        self._targetOs.downloadFiles()

    def build(self):
        workDir = os.path.join(self._tmpDir, "new-host-stage4")
        if isinstance(self._targetOs, gstage4.WorkDir):
            self._targetOs.build(self._arch, workDir)
        elif isinstance(self._targetOs, wstage4.WorkDir):
            self._targetOs.build(workDir)
        elif isinstance(self._targetOs, wstage4.WorkDir):
            self._targetOs.build(workDir)
        else:
            assert False

    def flush(self):
        if isinstance(self._targetOs, gstage4.WorkDir):
            pass
        elif isinstance(self._targetOs, wstage4.WorkDir):
            pass
        elif isinstance(self._targetOs, wstage4.WorkDir):
            pass
        else:
            assert False

    @staticmethod
    def __getStage4(path, arch, workDirClass):
        if os.path.exists(path):
            wdir = workDirClass(path)
            if wdir.is_build_finished():
                if arch is not None and wdir.get_arch() == arch:
                    return wdir
        return None
