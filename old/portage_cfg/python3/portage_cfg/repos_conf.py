import os
from .base import PortageConfigBase

class ReposConf(PortageConfigBase):
    def clean_repos_conf(self) -> None:
        repos_conf_dir = os.path.join(self.portage_dir, "repos.conf")
        if os.path.exists(repos_conf_dir):
            for file in os.listdir(repos_conf_dir):
                file_path = os.path.join(repos_conf_dir, file)
                if os.path.isfile(file_path):
                    os.remove(file_path)