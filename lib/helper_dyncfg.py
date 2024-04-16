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
        gentooMirrors = mrget.target_urls("mirror://gentoo", filter_key=lambda x: x["protocol"] in ["http", "https", "ftp"], max_count=3)
        rsyncMirrors = mrget.target_urls("mirror://gentoo-portage", filter_key=lambda x: x["protocol"] == "rsync", max_count=3)
        FmUtil.updateMakeConfVarAsValueSet(FmConst.portageCfgMakeConf, "GENTOO_MIRRORS", gentooMirrors)
        FmUtil.updateMakeConfVarAsValueSet(FmConst.portageCfgMakeConf, "RSYNC_MIRRORS", rsyncMirrors)

        # update /etc/portage/mirrors
        # FIXME: portage's solution is not good
        buf = ""
        for name in ["gog", "hb", "hf-co"]:
            if not mrget.MemoryCache().has_mirror(name):
                continue
            mlist = mrget.target_urls("mirror://%s" % (name), filter_key=lambda x: "url" in x and x["protocol"] in ["http", "https", "ftp"], max_count=3)
            if len(mlist) > 0:
                buf += name + "\t" + " ".join(mlist) + "\n"
        if buf != "":
            with open(FmConst.portageMirrorsFile, "w") as f:
                f.write(buf)
        else:
            FmUtil.forceDelete(FmConst.portageMirrorsFile)

    def updateParallelism(self, machine):
        # for BBKI
        if True:
            # determine parallelism parameters
            if FmUtil.hwcfgGetFanComponent(machine) is None:
                jobcountMake = 1
                loadavg = 1
            else:
                jobcountMake = multiprocessing.cpu_count() + 2
                loadavg = max(1, multiprocessing.cpu_count())

            # check/fix MAKEOPTS variable
            data = {}
            if True:
                if os.path.exists(FmConst.bbkiOptionsFile):
                    with open(FmConst.bbkiOptionsFile) as f:
                        data = json.load(f)
                if "make" not in data:
                    data["make"] = {}
                if "MAKEOPTS" not in data["make"]:
                    data["make"]["MAKEOPTS"] = ""
            if True:
                m = re.search("\\B--jobs(=([0-9]+))?\\b", data["make"]["MAKEOPTS"])
                if m is None:
                    data["make"]["MAKEOPTS"] += " --jobs=%d" % (jobcountMake)
                elif m.group(2) is None or int(m.group(2)) != jobcountMake:
                    data["make"]["MAKEOPTS"] = data["make"]["MAKEOPTS"].replace(m.group(0), "--jobs=%d" % (jobcountMake))
            if True:
                m = re.search("\\B--load-average(=([0-9\\.]+))?\\b", data["make"]["MAKEOPTS"])
                if m is None:
                    data["make"]["MAKEOPTS"] += " --load-average=%d" % (loadavg)
                elif m.group(2) is None or int(m.group(2)) != loadavg:
                    data["make"]["MAKEOPTS"] = data["make"]["MAKEOPTS"].replace(m.group(0), "--load-average=%d" % (loadavg))
            if True:
                data["make"]["MAKEOPTS"] = data["make"]["MAKEOPTS"].lstrip()
                with open(FmConst.bbkiOptionsFile, "w") as f:
                    json.dump(data, f)

        # for portage
        if True:
            # determine parallelism parameters
            if FmUtil.hwcfgGetFanComponent(machine) is None:
                jobcountMake = 1
                jobcountEmerge = 1
                loadavg = 1
            else:
                jobcountMake = int(FmUtil.getPhysicalMemorySize() / 1.6)           # each CPU consumes 1.6G memory on average, net-libs/wehkit-gtk needs this much, faint
                jobcountMake = min(jobcountMake, multiprocessing.cpu_count() + 2)
                assert jobcountMake >= 1

                jobcountEmerge = min(10, multiprocessing.cpu_count())

                loadavg = max(1, multiprocessing.cpu_count())

            # check/fix MAKEOPTS variable
            # for bug 559064 and 592660, we need to add -j and -l, it sucks
            value = FmUtil.getMakeConfVar(FmConst.portageCfgMakeConf, "MAKEOPTS")
            if True:
                m = re.search("\\B--jobs(=([0-9]+))?\\b", value)
                if m is None:
                    value += " --jobs=%d" % (jobcountMake)
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "MAKEOPTS", value.lstrip())
                elif m.group(2) is None or int(m.group(2)) != jobcountMake:
                    value = value.replace(m.group(0), "--jobs=%d" % (jobcountMake))
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "MAKEOPTS", value.lstrip())
            value = FmUtil.getMakeConfVar(FmConst.portageCfgMakeConf, "MAKEOPTS")
            if True:
                m = re.search("\\B--load-average(=([0-9\\.]+))?\\b", value)
                if m is None:
                    value += " --load-average=%d" % (loadavg)
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "MAKEOPTS", value.lstrip())
                elif m.group(2) is None or int(m.group(2)) != loadavg:
                    value = value.replace(m.group(0), "--load-average=%d" % (loadavg))
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "MAKEOPTS", value.lstrip())
            value = FmUtil.getMakeConfVar(FmConst.portageCfgMakeConf, "MAKEOPTS")
            if True:
                m = re.search("\\B-j([0-9]+)?\\b", value)
                if m is None:
                    value += " -j%d" % (jobcountMake)
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "MAKEOPTS", value.lstrip())
                elif m.group(1) is None or int(m.group(1)) != jobcountMake:
                    value = value.replace(m.group(0), "-j%d" % (jobcountMake))
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "MAKEOPTS", value.lstrip())
            value = FmUtil.getMakeConfVar(FmConst.portageCfgMakeConf, "MAKEOPTS")
            if True:
                m = re.search("\\B-l([0-9]+)?\\b", value)
                if m is None:
                    value += " -l%d" % (loadavg)
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "MAKEOPTS", value.lstrip())
                elif m.group(1) is None or int(m.group(1)) != loadavg:
                    value = value.replace(m.group(0), "-l%d" % (loadavg))
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "MAKEOPTS", value.lstrip())

            # check/fix EMERGE_DEFAULT_OPTS variable
            value = FmUtil.getMakeConfVar(FmConst.portageCfgMakeConf, "EMERGE_DEFAULT_OPTS")
            if True:
                m = re.search("\\B--jobs(=([0-9]+))?\\b", value)
                if m is None:
                    value += " --jobs=%d" % (jobcountEmerge)
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "EMERGE_DEFAULT_OPTS", value.lstrip())
                elif m.group(2) is None or int(m.group(2)) != jobcountEmerge:
                    value = value.replace(m.group(0), "--jobs=%d" % (jobcountEmerge))
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "EMERGE_DEFAULT_OPTS", value.lstrip())
            value = FmUtil.getMakeConfVar(FmConst.portageCfgMakeConf, "EMERGE_DEFAULT_OPTS")
            if True:
                m = re.search("\\B--load-average(=([0-9\\.]+))?\\b", value)
                if m is None:
                    value += " --load-average=%d" % (loadavg)
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "EMERGE_DEFAULT_OPTS", value.lstrip())
                elif m.group(2) is None or int(m.group(2)) != loadavg:
                    value = value.replace(m.group(0), "--load-average=%d" % (loadavg))
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "EMERGE_DEFAULT_OPTS", value.lstrip())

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
