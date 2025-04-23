#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import mrget
from fm_util import FmUtil
from fm_util import CcacheLocalService
from fm_param import FmConst
from helper_pkg_warehouse import PkgWarehouse


class DynCfgModifier:

    @classmethod
    def update(cls):
        cls._updateMirrors()
        cls._updateCcache()

        def raiseException(s):
            raise Exception(s)
        PkgWarehouse().checkMaintPkgSets(True, raiseException)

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
        for name in ["bittorrent", "gog", "hb", "hf-co", "librungame-repacks", "myabandonware-game"]:           # these are file mirrors
            try:
                mlist = mrget.target_urls("mirror://%s" % (name), protocols=["http", "https", "ftp"], max_count=3)
                if len(mlist) > 0:
                    buf += name + "\t" + " ".join(mlist) + "\n"
            except ValueError:
                pass
        for name in ["github"]:                                                                                 # these are git mirrors
            try:
                mlist = mrget.target_urls("mirror://%s" % (name), protocols=["git", "http", "https"], max_count=3)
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
