#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-


import functools
import strict_hwcfg
import multiprocessing
from fm_util import FmUtil


class HwInfo:

    def __init__(self):
        self.__mObj = None
        self.__cpuVendorModel = None

    @property
    def machine(self):
        return self._mObj

    def get_cpu_vendor(self):
        return self._cpuVendorModel[0]

    def get_cpu_model(self):
        return self._cpuVendorModel[1]

    def get_cpu_count(self):
        return multiprocessing.cpu_count()

    @functools.cache
    def get_mem_size_in_gb(self):
        return FmUtil.getPhysicalMemorySize()

    def get_cooling_level(self):
        # min level: 1, max level: 10
        for c in self._mObj.get_components():
            if c.get_type() == strict_hwcfg.ComponentType.FAN:
                return 10
        return 1

    @property
    def _mObj(self):
        if self.__mObj is None:
            self.__mObj = strict_hwcfg.probe()
        return self.__mObj

    @property
    def _cpuVendorModel(self):
        if self.__cpuVendorModel is None:
            for c in self._mObj.get_components():
                if c.get_type() == strict_hwcfg.ComponentType.CPU:
                    self.__cpuVendorModel = (c.get_vendor(), c.get_model())
            assert self.__cpuVendorModel is not None
        return self.__cpuVendorModel
