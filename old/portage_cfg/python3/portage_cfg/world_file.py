import os
import subprocess
from typing import List
from .base import PortageConfigBase

class WorldFile(PortageConfigBase):

    def get_installed_packages(self) -> List[str]:
        cmd = ["qlist", "-IC"]
        result = subprocess.run(cmd, capture_output=True, text=True)
        return result.stdout.strip().split("\n")

    def add_package(self, package: str) -> None:
        world_file = os.path.join(self.portage_dir, "world")
        with open(world_file, "r+") as f:
            packages = f.read().splitlines()
            if package not in packages:
                packages.append(package)
                f.seek(0)
                f.write("\n".join(packages))
                f.truncate()

    def remove_package(self, package: str) -> None:
        world_file = os.path.join(self.portage_dir, "world")
        with open(world_file, "r+") as f:
            packages = f.read().splitlines()
            if package in packages:
                packages.remove(package)
                f.seek(0)
                f.write("\n".join(packages))
                f.truncate()