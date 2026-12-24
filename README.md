# SkillBridge

A local, review-first Claude skill converter for Codex. Python 3.10+ on macOS or Linux. Run `python3 -m skillbridge` from this checkout or install with `python3 -m pip install .` in a virtual environment. For natural-language operation copy the bundled skills/skillbridge folder into your Codex skills directory and invoke $skillbridge.

## Compatibility Maximisation Mode

```sh
skillbridge import ./demo
skillbridge maximize demo --target 95
# Review the entire preview, then substitute its Approval value
skillbridge maximize demo --target 95 --approve TOKEN
skillbridge maximize --all --target 80
skillbridge maximize demo --profile balanced
skillbridge maximize demo --dry-run
skillbridge history demo
skillbridge compare demo --from v1 --to v2
skillbridge explain demo
skillbridge explain demo --change T-001
skillbridge revert demo --change T-001
skillbridge switch demo --profile balanced
skillbridge verify demo
skillbridge report demo --format html > report.html
skillbridge export demo --export ./reviewed
skillbridge save ./edited/demo
skillbridge revert demo --initial
skillbridge revert demo --original --export ./archive
```

Use a new destination for exports. Import stores an unchanged v1 in ~/.skillbridge (override SKILLBRIDGE_HOME). It doubles as the initial working version. Original export is archival only. Files are stored as bytes. Permissions, empty directories and symlinks are unsupported. Keep storage private and outside imports. Hash checks detect snapshot corruption. The local index must be trusted.

Maximize, save, switch and working-version reversions preview until repeated with --approve TOKEN. Review each skill separately after bulk preview. --dry-run defaults to balanced and never commits. --approve-each adds interactive confirmation for every new transformation. Use --cascade to preview dependent reversals. Save creates a custom baseline. Switching starts from v1 and keeps earlier history. No automatic installation or overwriting of live skills.

| Profile | Default target | Additional permitted changes |
|---|---:|---|
| preservation | 25 | line ending normalization |
| minimal | 50 | tool wording, invocation and path translation |
| balanced | 75 | checklist workflow and Python interpreter portability |
| aggressive | 95 | chat clarification substitution |
| maximum | 100 | chat progress tracking emulation and reviewed semantic patches |

Targets from 0–100 choose a profile by the next upper bound unless explicitly set. The greedy search prefers lower intensity and shorter edits among candidates meeting the target. It stops at the target, a fixed point or the iteration budget. Global minimality is unproven.

Use --config settings.json with e.g. `{"target":95,"iterations":8,"limit":4,"preserve":["*.py"],"disable":["workflow","architecture"],"approve_each":true}`. Optional profile sets a ceiling. CLI equivalents include --iterations, --limit 1–5, repeated --preserve (path glob or literal in replacement source), --disable and --select (categories metadata, tools, paths, scripts, workflow, native, architecture, dependencies). --format accepts json, md or html. Reports may contain sensitive source text.

## Evidence and trust

Provisional static points are metadata 20, body 10, tool checks 20, paths 15, workflow 15 and scripts 10. The remaining 10 are withheld. A 95 or 100 request will therefore report an unmet target. Detectors cover a limited vocabulary. Absence of known incompatibilities cannot establish behavioral equivalence. Agent output varies. Contract extraction, security filters and dependency inference are heuristic. Review licenses, permissions, path resolution, bundled code and all proposed changes manually.

--tests checks.json accepts an array like `[{"file":"SKILL.md","contains":"Never bypass approval"}]`. Failed checks block saving. For behavioral checks explicitly supply --runner /absolute/trusted.py. This runs local Python with your privileges in a temporary working directory. It receives a JSON map of paths to base64 contents on stdin and returns a nonempty JSON map of check names to booleans. Use only independent, reviewed code that treats files as data. Python isolated mode provides no OS sandbox. The same runner hash is required on subsequent edits and verification. Fidelity is the fraction of supplied checks passing, with runner results taking precedence. Overall contract coverage remains unknown.

For Codex proposals use --profile maximum --patches edits.json with a trusted runner. Example array element is `{"file":"SKILL.md","category":"native","old":"Use AskUserQuestion","new":"Ask in chat and wait for the answer","reason":"Preserve clarification"}`. Supported semantic categories are workflow, scripts, native, architecture and dependencies. Dependency proposals additionally need --dependencies. Only single-line literal substitutions in existing text files are supported. Confirm the proposal preserves functionality before approval.

## Verification and roadmap

Run `python3 -m unittest -v`. The implementation covers directory import, bounded optimization, local validation, reversible history and offline reporting. Further work includes a calibrated scoring rubric, broader native adapter generation, isolated cross-platform behavioral fixtures, stronger semantic dependency analysis, independent profile branches and live Codex installation tests.

## Reviewing security findings

Run `skillbridge verify NAME` to see the file, line, rule and severity of each scanner match. A blocked finding prevents working-version export. A narrowly recognized recursive-delete pattern in a standalone YAML documentation example requires review. Inspect the surrounding instructions and the entire package before using `skillbridge export NAME --export NEW_DIRECTORY --reviewed-snapshot HASH` with the exact reviewed snapshot hash. That flag cannot clear a blocked finding. Historical evidence in reports reflects the scanner used when the version was saved.

If a plugin-root reference points outside the bundled files, SkillBridge reports the missing resource and leaves the original path intact. Discovery in Codex does not establish that Claude plugin hooks or other runtime services work.
