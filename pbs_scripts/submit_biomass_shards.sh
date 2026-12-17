#!/bin/bash
# Submit the Sentinel-2 feature pull as N parallel shards.
#   bash pbs_scripts/submit_biomass_shards.sh 20 "--season-windows"
# Re-running is safe and is how you resume: a paddock whose parquet already exists is skipped,
# so a shard that hit walltime just picks up where it stopped.
set -euo pipefail
N=${1:-20}
EXTRA=${2:-}
cd /home/147/cb8590/Projects/agriwebb
for i in $(seq 0 $((N-1))); do
    qsub -v SHARD="$i",NSHARDS="$N",EXTRA="$EXTRA" pbs_scripts/extract_s2_biomass_shard.pbs
done
echo "submitted $N shards (EXTRA='$EXTRA')"
