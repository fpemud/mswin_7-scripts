#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import re
import glob
import gzip
import shutil
import pathlib
from fm_util import FmUtil
from fm_param import FmConst


class PkgMerger:

    def __init__(self):
        self.fnAutoUse = os.path.join(FmConst.portageCfgUseDir, "99-autouse")
        self.fnBreakCycle = os.path.join(FmConst.portageCfgUseDir, "99-break-cycle")

    def touchPortageTree(self):
        FmUtil.cmdCallIgnoreResult("emerge", "-s", "non-exist-package")

    def fetchPkg(self, pkgName):
        with _FakeUsrSrcLinuxDirectory():
            while self._updateUseFlag("emerge -p %s" % (pkgName)):
                pass
            FmUtil.cmdExec("emerge", "--fetchonly", pkgName)
            FmUtil.forceDelete(self.fnBreakCycle)

    def doEmerge(self, cmd, autouse=True):
        with _FakeUsrSrcLinuxDirectory():
            while autouse and self._updateUseFlag("emerge -p %s" % (cmd)):
                pass
            FmUtil.shellExec("emerge %s" % (cmd))
            if os.path.exists(self.fnBreakCycle):
                FmUtil.forceDelete(self.fnBreakCycle)
                FmUtil.shellExec("emerge %s" % (cmd))
            FmUtil.forceDelete("/var/tmp/portage")          # sometimes emerge leaves /var/tmp/portage behind

    def reInstallPkg(self, pkgNameVer):
        with _FakeUsrSrcLinuxDirectory():
            FmUtil.cmdCallIgnoreResult("emerge", "-1", "=%s" % (pkgNameVer))
            FmUtil.forceDelete("/var/tmp/portage")          # sometimes emerge leaves /var/tmp/portage behind

    def reInstallWorld(self):
        with _FakeUsrSrcLinuxDirectory():
            FmUtil.cmdCallIgnoreResult("emerge", "-e", "@world")
            FmUtil.forceDelete("/var/tmp/portage")          # sometimes emerge leaves /var/tmp/portage behind

    def unInstallPkg(self, pkgName):
        FmUtil.cmdExec("emerge", "-C", pkgName)

    def _updateUseFlag(self, pretendCmd):
        listBreakCycle = []
        listAutoUse = []

        rc, out = FmUtil.shellCallWithRetCode(pretendCmd)
        if True:
            bStart = False
            for line in out.split("\n"):
                if not bStart:
                    if line == "It might be possible to break this cycle":
                        bStart = True
                    continue
                if line == "":
                    bStart = False
                    break
                m = re.fullmatch(r"- (\S+/\S+) \(Change USE: (\S+)\)", line)
                if m is not None:
                    useFlagList = m.group(2).split(" ")
                    useFlagList = [x[1:] if x.startswith("+") else x for x in useFlagList]      # +minimal -> minimal
                    listBreakCycle.append((m.group(1), useFlagList))

        if True:
            bStart = False
            for line in out.split("\n"):
                if not bStart:
                    if line == "The following USE changes are necessary to proceed:":
                        bStart = True
                    continue
                if line == "":
                    bStart = False
                    break
                if line.startswith(" ") or line.startswith("#"):
                    continue
                tlist = line.split(" ")
                pkgAtom = tlist[0]
                useList = tlist[1:]
                if any(x.startswith("-") for x in useList):
                    # unable to process USE flag "-*"
                    # return False so that error can be reported to user
                    return False
                listAutoUse.append((tlist[0], tlist[1:]))

        if len(listBreakCycle) > 0:
            pkgAtom, useFlagList = listBreakCycle[0]
            newLine = "=%s %s\n" % (pkgAtom, " ".join(useFlagList))

            if os.path.exists(self.fnBreakCycle):
                buf = pathlib.Path(self.fnBreakCycle).read_text()
                if newLine in buf:
                    # duplicate hint found, it should not happen
                    # return False so that error can be reported to user
                    FmUtil.forceDelete(self.fnBreakCycle)
                    return False
                buf += newLine
            else:
                buf = newLine

            with open(self.fnBreakCycle, "w") as f:
                f.write(buf)

        if len(listAutoUse) > 0:
            buf = pathlib.Path(self.fnAutoUse).read_text()
            buf = FmUtil.portageMergeCfgUseFileByUseFlagList(buf, listAutoUse)
            with open(self.fnAutoUse, "w") as f:
                f.write(buf)

        return len(listAutoUse) > 0 or len(listBreakCycle) > 0


class _FakeUsrSrcLinuxDirectory:

    def __init__(self, prefix=None):
        self.prefix = prefix if prefix is not None else ""

    def __enter__(self):
        if not self._checkUsrSrc():
            raise Exception("invalid /usr/src")

        bootDir = "%s/boot" % (self.prefix)
        dstDir = "%s/usr/src/linux" % (self.prefix)
        try:
            os.makedirs(dstDir, exist_ok=True)
            self._fillUsrSrcLinux(bootDir, dstDir)
            return self
        except Exception:
            self._close()
            raise

    def __exit__(self, type, value, traceback):
        assert self._checkUsrSrc()
        self._close()

    def _checkUsrSrc(self):
        if not os.path.exists("%s/usr/src" % (self.prefix)):
            return True
        else:
            for fn in os.listdir("%s/usr/src" % (self.prefix)):
                if fn == "linux":
                    continue
                if fn == ".keep":
                    continue
                return False
            return True

    def _fillUsrSrcLinux(self, bootDir, dstDir):
        flist = glob.glob(os.path.join(bootDir, "config-*"))
        flist = [x for x in flist if not x.endswith(".rules")]
        if flist != []:
            fn = flist[0]           # example: /mnt/gentoo/boot/config-x86_64-4.11.9
            shutil.copyfile(fn, os.path.join(dstDir, ".config"))
            ver = os.path.basename(fn).split("-")[2]
            version = ver.split(".")[0]
            patchlevel = ver.split(".")[1]
            sublevel = ver.split(".")[2]
        else:
            with gzip.open("/proc/config.gz", "rb") as f_in:
                with open(os.path.join(dstDir, ".config"), "wb") as f_out:
                    shutil.copyfileobj(f_in, f_out)
            version = FmUtil.shellCall("uname -r | /usr/bin/cut -d '.' -f 1")
            patchlevel = FmUtil.shellCall("uname -r | /usr/bin/cut -d '.' -f 2")
            sublevel = FmUtil.shellCall("uname -r | /usr/bin/cut -d '.' -f 3")

        with open(os.path.join(dstDir, "Makefile"), "w") as f:
            f.write("# Faked by fpemud-refsystem to fool linux-info.eclass\n")
            f.write("\n")
            f.write("VERSION = %s\n" % (version))
            f.write("PATCHLEVEL = %s\n" % (patchlevel))
            f.write("SUBLEVEL = %s\n" % (sublevel))
            f.write("EXTRAVERSION = \n")

    def _close(self):
        if os.path.exists("%s/usr/src" % (self.prefix)):
            shutil.rmtree("%s/usr/src" % (self.prefix))
