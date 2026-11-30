# Reproducibility

Run the locked environment, tests and CLI commands in the [README](../README.md). The input paths are read-only. Put detailed output in an ignored private directory and use a separate directory for aggregate output. The tool checks that neither output location intersects an input tree.

The comparison command generates the clinical-spreadsheet summaries after checking the actual mask results. It saves private examination and component CSVs, both technical manifests, duplicate candidates, a detailed comparison and the runtime package inventory. Redirect stdout and stderr to a private log if needed.

The aggregate result files contain statistical values and check counts. The exact local environment used for the supplied results is listed in [the environment record](../results/environment.json) and dependency artifacts are pinned in [uv.lock](../uv.lock).
