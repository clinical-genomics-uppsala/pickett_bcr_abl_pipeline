import re
from pathlib import Path

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[2]
SITES = ("marvin", "miarka", "berk")


def load_yaml(relative_path):
    return yaml.safe_load((ROOT / relative_path).read_text())


@pytest.mark.parametrize("site", SITES)
def test_site_config_and_profile_share_one_install_root(site):
    # The containers, Hydra modules and wrappers all come from one installed
    # package, so a profile pointing at another root than the site config runs
    # half the workflow against a different installation.
    site_config = load_yaml(f"config/site_configs/site_config_{site}.yaml")
    profile = load_yaml(f"profiles/{site}/config.yaml")

    install_root = Path(site_config["APPTAINER_CACHE"]).parent
    assert Path(site_config["hydra_local_path"]).parent == install_root
    assert Path(profile["singularity-prefix"]) == Path(site_config["APPTAINER_CACHE"])

    # Snakemake collapses any run of slashes after "git+file:" into one, so
    # "git+file://berkscale/..." and "git+file:///berkscale/..." are the same.
    wrapper_dir = re.sub(r"^git\+file:/+", "/", profile["wrapper-prefix"])
    assert Path(wrapper_dir).parent == install_root
