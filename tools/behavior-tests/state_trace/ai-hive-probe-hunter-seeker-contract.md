# Original Hunter-Seeker Algorithm and a rival Probe Team

The original Crossfire Scenario Editor assigns The Hunter-Seeker Algorithm to Gaia’s Landing on the first turn. The recorder opens Edit Secret Projects, selects the named project, chooses Gaia’s Landing from the original location/status picker, and confirms the selection. It reads all 64 project location slots before and after assignment. Only entry 15 changes, from unbuilt to Gaia’s Landing, native base slot 0. The editor is then deactivated and the stock Gaian Scout is held at that city.

The Gaian Scout and declared Hive inputs match the frozen held-Scout case. The same original Hive Probe Team starts (19, 69) with the same Vendetta and local sight. During the ordinary Hive turn it moves to (18, 68) and the original Communications Officer offers a transmission from Chairman Yang on Channel 10. The actual Close the Channel reply resumes the game and the Probe Team finishes at (17, 67), with both moves recorded in the original coordinate writes. The team survives, and the guarded observer records no entry to the tested Probe routine, no watched removal, and no Centauri Ecology ownership write through MY2102. Gaian ownership remains present and Hive ownership remains absent. Gaia’s Landing retains the project.

The paired project-free route entered the Probe routine against the capital, showed the download notice, and acquired the technology. The protection trace records the project and location dialog controls, actual incoming choice rectangles, measured final HUD and native state of all seven factions. It covers the specific route after genuine original editor placement. The original destruction notice and AI scoring remain unobserved.

Run from `tools/behavior-tests` with the original assets and isolated Wine/Python runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-probe-hunter-seeker.json \
  --output /tmp/ai-hive-probe-hunter-seeker.json --repeat 2 --jobs 1 --timeout 600 \
  --command "python -m state_trace.ai_hive_probe_hunter_seeker_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/hunter-seeker-private"
python -m unittest test_ai_hive_probe_hunter_seeker_reference
```

Original game assets, raw images and exploratory native diagnostics stay private.
