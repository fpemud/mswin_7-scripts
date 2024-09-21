#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import glob
import mrget
import shutil
import filecmp
from fm_util import FmUtil
from fm_util import CcacheLocalService
from fm_param import FmConst


class DynCfgModifier:

    @classmethod
    def update(cls):
        cls._updateMirrors()
        cls._updateCcache()
        cls._updateMaintPkgSets()

    @staticmethod
    def _updateMirrors():
        # update /etc/portage/make.conf
        gentooMirrors = mrget.target_urls("mirror://gentoo", protocols=["http", "https", "ftp"], max_count=3)
        rsyncMirrors = mrget.target_urls("mirror://gentoo-portage", protocols=["rsync"], max_count=3)
        FmUtil.updateMakeConfVarAsValueSet(FmConst.portageCfgMakeConf, "GENTOO_MIRRORS", gentooMirrors)
        FmUtil.updateMakeConfVarAsValueSet(FmConst.portageCfgMakeConf, "RSYNC_MIRRORS", rsyncMirrors)

        # update /etc/portage/mirrors
        # FIXME: portage's solution is not good
        buf = ""
        for name in ["gog", "hb", "hf-co", "myabandonware-game"]:
            try:
                mlist = mrget.target_urls("mirror://%s" % (name), protocols=["http", "https", "ftp"], max_count=3)
                if len(mlist) > 0:
                    buf += name + "\t" + " ".join(mlist) + "\n"
            except ValueError:
                pass
        if buf != "":
            with open(FmConst.portageMirrorsFile, "w") as f:
                f.write(buf)
        else:
            FmUtil.forceDelete(FmConst.portageMirrorsFile)

    @staticmethod
    def _updateCcache():
        value = FmUtil.getMakeConfVar(FmConst.portageCfgMakeConf, "FEATURES")
        if value != "":
            valueList = value.split(" ")
        else:
            valueList = []

        c = CcacheLocalService()
        if c.is_enabled():
            if "ccache" not in valueList:
                valueList.append("ccache")
                FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "FEATURES", " ".join(valueList))
        else:
            if "ccache" in valueList:
                valueList.remove("ccache")
                FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "FEATURES", " ".join(valueList))

    @staticmethod
    def _updateMaintPkgSets():
        fnList = []
        for fullfn in glob.glob("/home/*/maint/*/@pkgset"):
            tlist = FmUtil.realPathSplit(fullfn)
            fn2 = "maint-" + tlist[2] + "-" + tlist[4]
            print(fn2)
            fullfn2 = os.path.join(FmConst.portageCfgSetsDir, fn2)
            if not os.path.exists(fullfn2) or not filecmp.cmp(fullfn, fullfn2):
                os.makedirs(FmConst.portageCfgSetsDir, exist_ok=True)
                shutil.copy(fullfn, fullfn2)
            fnList.append(fn2)

        if os.path.exists(FmConst.portageCfgSetsDir):
            for fn in os.listdir(FmConst.portageCfgSetsDir):
                if fn.startswith("maint-") and fn not in fnList:
                    FmUtil.forceDelete(os.path.join(FmConst.portageCfgSetsDir, fn))
            if len(os.listdir(FmConst.portageCfgSetsDir)) == 0:
                os.rmdir(FmConst.portageCfgSetsDir)
