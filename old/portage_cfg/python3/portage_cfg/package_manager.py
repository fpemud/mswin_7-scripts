import subprocess
from typing import List, Optional
from .base import PortageConfigBase

class PackageManager(PortageConfigBase):
    def emerge_package(self, package: str, options: Optional[List[str]] = None) -> None:
        cmd = ["emerge"]
        if options:
            cmd.extend(options)
        cmd.append(package)
        subprocess.run(cmd, check=True)

    def update_system(self) -> None:
        subprocess.run(["emerge", "--update", "--deep", "--newuse", "@world"], check=True)