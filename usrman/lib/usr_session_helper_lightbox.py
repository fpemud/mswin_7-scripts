#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import subprocess
from usr_session_common import UsrSessionHelperBase


class UsrSessionHelperLightbox(UsrSessionHelperBase):

    def __init__(self, session_id, **kwargs):
        super().__init__(parent, session_id)

        self._seat = os.environ["XDG_SEAT"]

    def start(self, machine):
        command = ["lightbox"]
        subprocess.Popen(command)
