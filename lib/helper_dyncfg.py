#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import mrget
import portage_cfg
from fm_util import FmUtil
from fm_util import CcacheLocalService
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
        makeConf = portage_cfg.MakeConf()
        gentooMirrors = mrget.target_urls("mirror://gentoo", protocols=["http", "https", "ftp"], max_count=3)
        rsyncMirrors = mrget.target_urls("mirror://gentoo-portage", protocols=["rsync"], max_count=3)
        makeConf.update_var_as_value_set("GENTOO_MIRRORS", gentooMirrors)
        makeConf.update_var_as_value_set("RSYNC_MIRRORS", rsyncMirrors)

        # update /etc/portage/mirrors
        # FIXME: portage's solution is not good
        portageCfgDir = portage_cfg.PortageConfigDir()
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
            with open(portageCfgDir.mirrors_file_path, "w") as f:
                f.write(buf)
        else:
            FmUtil.forceDelete(portageCfgDir.mirrors_file_path)

    @staticmethod
    def _updateCcache():
        makeConf = portage_cfg.MakeConf()

        value = makeConf.get_var("FEATURES")
        if value != "":
            valueList = value.split(" ")
        else:
            valueList = []

        c = CcacheLocalService()
        if c.is_enabled():
            if "ccache" not in valueList:
                valueList.append("ccache")
                makeConf.set_var("FEATURES", " ".join(valueList))
        else:
            if "ccache" in valueList:
                valueList.remove("ccache")
                makeConf.set_var("FEATURES", " ".join(valueList))
