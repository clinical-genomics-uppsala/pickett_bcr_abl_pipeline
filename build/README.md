# Building the offline package (Miarka and Berk)

Run the build on Marvin, where the source reference files and the tested
container images are available. The resulting archive contains the pipeline,
a relocatable Python environment, pinned Hydra modules, Snakemake wrappers,
the cluster profiles and site configs, containers and references. The same
archive is installed on Miarka and on Berk (its file name says `miarka` for
historical reasons). The launchers remain separately versioned in
`pipeline_start_scripts` (`miarka/` and `berk/`) and are not part of this
package.

The pipeline itself is cloned by the build script into a temporary directory;
it does not need to be installed in its final location first. Local
pipeline-owned reference URLs are rewritten to that temporary checkout during
the build. The external reference sources and the container cache still need to be
readable on the build host.

```bash
module load miniconda3

bash build/build_pickett_package.sh \
  --pipeline-ref Miarka \
  --package-version v0.3.0-rc3 \
  --work-dir /path/to/build-work \
  --output-dir "$PWD/build-output"
```

Choose a `--work-dir` on a filesystem with enough free space for the unpacked
references, Python environment, containers and build caches. The script also
directs Python, Hydra, conda and pip temporary data there. The filesystem used
by `--output-dir` must separately have room for the final compressed archive.

## Building under Slurm

Most of the build is CPU and I/O bound, and compressing the archive dominates
the wall clock. Submit the build instead of running it on the login node:

```bash
module load miniconda3

sbatch -A <account> -p <partition> -N 1 -n 1 -c 16 -t 12:00:00 \
  -J pickett-package -o pickett-package_%j.out \
  --wrap "bash build/build_pickett_package.sh \
    --pipeline-ref Miarka \
    --package-version v0.3.0-rc3 \
    --work-dir /path/to/build-work \
    --output-dir /path/to/build-output"
```

Request the cores with `-c`, not `-n`. The build is one process that threads
internally, and only `--cpus-per-task` both sets `SLURM_CPUS_PER_TASK` and
keeps the cores on a single node. Asking for `-n 16` instead spreads 16 tasks
over the partition and leaves the script compressing with whatever `nproc`
reports on the batch node.

Submit from the repository root, since `sbatch` runs the wrapped command in the
submission directory. `sbatch` exports the current environment by default, so
load `miniconda3` before submitting. The build clones from GitHub and installs
from PyPI, so the compute node needs outgoing network access.

A build that is killed rather than failed, by a timeout or by preemption on a
low-priority partition, leaves a partial archive in `--output-dir` and a
`pickett-package.*` directory in `--work-dir`. The script refuses to overwrite
an existing archive, so remove both before resubmitting.

The archive is compressed with `pigz` across `--threads` cores, which defaults
to `SLURM_CPUS_PER_TASK` inside an allocation and to every core on the machine
outside one. This only changes how fast the archive is written: `pigz` produces
an ordinary gzip stream, so the artifact stays a `.tar.gz` that plain
`tar -xzf` unpacks on Miarka. If `pigz` is missing the script warns and falls
back to single-threaded `gzip`.

For the final release, use an immutable Git tag or commit for `--pipeline-ref`
and use the same release name for `--package-version`.

The build refuses to continue if a required reference, checksum, module
revision, profile or container is missing. Existing output archives are never
overwritten. Local reference sources are checked for existence and read access
before the Python environment or large reference trees are built; Hydra then
performs the checksum validation while materializing the references.

## Install

The same archive is installed on every cluster. Extract it under the
installation root and run `conda-unpack` once, which rewrites the build paths
inside the relocatable Python environment. Each cluster has its own launcher in
`pipeline_start_scripts` (`miarka/`, `berk/`).

```bash
sha256sum -c pickett_v0.3.0-rc3_miarka_offline.tar.gz.sha256

INSTALL_ROOT=/path/to/installation/root
mkdir -p "$INSTALL_ROOT"
tar -xzf pickett_v0.3.0-rc3_miarka_offline.tar.gz -C "$INSTALL_ROOT"
"$INSTALL_ROOT/v0.3.0-rc3/venv_pickett/bin/conda-unpack"
```

The launchers run Snakemake in the current directory, so start them from a new
analysis directory. Smoke-test the installation with `--dry-run` before
processing data:

```bash
mkdir -p /path/to/a/new/test/analysis && cd /path/to/a/new/test/analysis

bash /path/to/pipeline_start_scripts/<cluster>/start_wp2_abl.sh \
  --bin-path "$INSTALL_ROOT" \
  --pickett-version v0.3.0-rc3 \
  --inbox-path /path/to/a/test/run \
  --dry-run
```

The result files end up in `Results/` in the analysis directory and the Slurm
logs in `slurm/`.

The Berk launcher stops if `config/site_configs/site_config_berk.yaml` or
`profiles/berk/config.yaml` is missing from the package, which happens with a
package built before those files were added to the pipeline.
