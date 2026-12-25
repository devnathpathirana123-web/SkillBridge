# SkillBridge

A local, review-first Claude skill converter for Codex, Cursor and Gemini CLI. Python 3.10+ on Windows, macOS or Linux. Run `python3 -m skillbridge` from this checkout or install with `python3 -m pip install .` in a virtual environment. For natural-language operation, copy the bundled `skills/skillbridge` folder into your client's skills directory and keep the CLI on PATH.

## Choose a platform

| Platform | Project export | How to request the skill |
|---|---|---|
| `codex` (default) | `.agents/skills/demo/` | `$demo` |
| [`cursor`](https://cursor.com/docs/context/skills) | `.cursor/skills/demo/` | `/demo` in Agent chat |
| [`gemini`](https://geminicli.com/docs/cli/skills/) | `.gemini/skills/demo/` | Describe the task or ask Gemini CLI to use the demo skill |

Start with a folder called `demo` containing a SKILL.md file. Review the preview before replacing TOKEN with its Approval value. Use an existing project directory you control.

```sh
skillbridge import ./demo
skillbridge maximize demo --platform cursor --target 95
skillbridge maximize demo --platform cursor --target 95 --approve TOKEN
skillbridge export demo --platform cursor --project ./my-project
```

For Gemini CLI repeat the last three commands with `--platform gemini` and a fresh token. The platform is saved per version. Changing platforms rebuilds from the original, so manually saved edits may need reapplying. A preview leaves the active version untouched. Existing exports are never overwritten. The destination folder uses the skill name in the header. Use separate project folders for testing clients that also read .agents/skills to avoid duplicate names.

The converters adjust supported tool descriptions and self-invocation examples. Cursor keeps slash syntax, Gemini CLI receives natural-language requests, and Codex uses dollar mentions. The same static scoring rubric applies to all three. No model API key is needed for conversion. Gemini support targets the CLI, not a standalone model API or web chat.

### Cross-platform checks

Three sample exports (Example Command, CLAUDE.md Improver and Playground) were enabled in Codex and Gemini CLI 0.74.1. Gemini ignored the untrusted test workspace, so its loader check used a temporary user skills folder. The three Cursor folders matched the original 12 files byte for byte. Live Cursor discovery and end-to-end model execution remain unverified.

## Windows quick start

With Git and Python 3.10 or newer installed, open PowerShell in a folder where you want to keep SkillBridge.

```powershell
git clone https://github.com/devnathpathirana123-web/SkillBridge.git
Set-Location SkillBridge
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
$sb = ".\.venv\Scripts\skillbridge.exe"
& $sb --help
```

Try a preview with the bundled meta-skill. This example uses a separate temporary data directory for the current PowerShell session.

```powershell
$previousHome = $env:SKILLBRIDGE_HOME
$env:SKILLBRIDGE_HOME = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
& $sb import ".\skills\skillbridge"
& $sb maximize skillbridge --target 95 --dry-run
& $sb verify skillbridge
$env:SKILLBRIDGE_HOME = $previousHome
```

No WSL or PowerShell activation script is required. The default data directory is `$HOME\.skillbridge`. Use UTF-8 JSON, optionally with a byte order mark. Quote paths with spaces and use forward slashes in package-relative paths inside JSON. Use a local folder without junctions or cloud placeholders. The converter runs natively on Windows. Imported skills that call Bash or Unix tools may still require those tools.

## Applications and test results

**18 of 19 skills loaded in Codex.** In a separate loader test, all three earlier samples also loaded, including Hookify after review. Loading means Codex discovered and enabled the skill. Full workflows still need testing.

| Application | What we tested | Observed result |
|---|---|---|
| Analyze session usage | A synthetic transcript contained three records for two distinct requests. One record updated an earlier count. | The exported Session Report analyzer counted two requests, 60 input tokens including 40 cached, and 20 output tokens. All totals matched. |
| Read plugin settings | A sample file contained two settings and a conflicting value in the document body. | The exported Plugin Settings parser returned both header values correctly and ignored the conflicting body text. |
| Plan a workshop or team assessment | Five Champion Kit skills used a Claude question tool. | SkillBridge rewrote 12 prompts for chat. Reversing those substitutions reproduced the original text, including choices and consent wording. Other Claude tool references remain. |
| Explore a design or dataset | Playground linked to six template files. | All six links resolved after export. Generated interfaces were outside this test. |
| Review a hook tutorial | Hook Development included a destructive command as JSON test input inside a shell example. | The scanner blocked export at line 396 of the advanced reference. The example was never run. |

### What the numbers cover

The [Anthropic plugin snapshot](https://github.com/anthropics/claude-plugins-official/tree/c9308d8f85c0dd11919e9c9620743e5246980241/plugins) supplied 80 files across 19 new skills. [SkillBridge bef0f36](https://github.com/devnathpathirana123-web/SkillBridge/tree/bef0f36) processed the batch with a target of 100. Five packages changed, 13 passed through unchanged, and one stayed blocked. All 18 exports preserved their supporting files and restored the original file contents byte for byte. Codex Desktop 0.177.4 listed all 18 as enabled in an isolated workspace.

The two utility tests used synthetic inputs. The other checks covered file integrity, prompt text, security findings and loader discovery. No skill reached a static score of 100. These results do not establish native Claude hook support, automatic permission enforcement or complete behavioral equivalence.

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
