#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import re
import json
import mrget
import multiprocessing
from fm_util import FmUtil
from fm_util import CcacheLocalService
from fm_param import FmConst


class DynCfgModifier:

    def updateMirrors(self):
        # update /etc/portage/make.conf
        gentooMirrors = mrget.target_urls("mirror://gentoo", protocols=["http", "https", "ftp"], max_count=3)
        rsyncMirrors = mrget.target_urls("mirror://gentoo-portage", protocols=["rsync"], max_count=3)
        FmUtil.updateMakeConfVarAsValueSet(FmConst.portageCfgMakeConf, "GENTOO_MIRRORS", gentooMirrors)
        FmUtil.updateMakeConfVarAsValueSet(FmConst.portageCfgMakeConf, "RSYNC_MIRRORS", rsyncMirrors)

        # update /etc/portage/mirrors
        # FIXME: portage's solution is not good
        buf = ""
        for name in ["gog", "hb", "hf-co"]:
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

    def updateCcache(self):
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
