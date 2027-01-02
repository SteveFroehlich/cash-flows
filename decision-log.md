# Decision log

## Human decisions

### decision-H004: Stage raw redactor input on ephemeral RAM disk

- **Status:** Human approved
- **Decision type:** technical
- **Decision date:** 2027-01-01 19:02
- **Context:** The PII redactor read unredacted bank exports from the hardcoded host path `/tmp/transactions`. That folder lives on disk, so raw files can persist through APFS copy-on-write, Time Machine snapshots, and other local copies. Commit `8a27912` added `pii-redactor-component/security-and-secure-data.md`, which stages those files on an in-memory volume at `~/SecureRAM` to complete avoid any write to disk.
- **Options:**
  1. **Path and scripts** — mount `~/SecureRAM` into the redactor, and add setup/teardown scripts from the security note.
  2. **Path only** — change the input path and docs; leave RAM-disk setup as the manual steps in the security note.
  3. **Path and mount check** — change the path, and make `run.sh` fail if `~/SecureRAM` is not mounted; leave setup/teardown manual.
  4. **Raw-file layout** — put files directly in `~/SecureRAM`, or in `~/SecureRAM/transactions`.
  5. **Doc scope** — update only `pii-redactor-component`, or also update every `/tmp/transactions` mention in the repo.
- **Why human judgment:** This is a security-boundary choice about where unredacted financial files live before redaction, and how much of the RAM-disk workflow the component should own.
- **Blocked work:** Cleared. The redactor input path, helper scripts, and docs can follow this staging location.
- **Choice:** Option 1, with raw files in `~/SecureRAM/transactions`, and with every `/tmp/transactions` mention updated. `scripts/setup-secure-ram.sh` mounts the RAM disk and creates that folder. `scripts/teardown-secure-ram.sh` detaches it. Docker Compose mounts `~/SecureRAM/transactions` read-only at `/data/in`. `scripts/redact-docker.sh` refuses to run when the RAM disk is not mounted. Tests override the input mount with `REDACT_IN=tests/fixtures`.
- **Rationale:** Unredacted exports stay in volatile RAM until redaction finishes. The subdirectory keeps the mount point separate from the files Docker reads. Scripts make the documented setup repeatable, and the mount check keeps a missing RAM disk from turning into an on-disk fallback folder.
- **Tradeoffs:** Each run needs the RAM disk mounted first. Setup asks for a password because Spotlight indexing can be disabled only with root. The workflow is macOS-specific (`hdiutil`, `newfs_hfs`, `mdutil`). A reboot or teardown wipes any raw files still on the volume.
- **Reversibility:** Easy. The previous bind mount can be restored, and the helper scripts can be removed.

### decision-H003: Keep household redaction rules in a local overlay

- **Status:** Human approved
- **Decision type:** technical
- **Decision date:** 2026-12-30 14:28
- **Context:** The repo needs to be cloneable on another machine. `redaction-config.yaml` mixed generic engine settings with household-specific find/replace strings. Those strings identify institutions, payroll, location, and providers, so they should stay out of git.
- **Options:**
  1. **Local overlay copied outside git** — commit generic `redaction-config.yaml`; keep household rules in gitignored `redaction-config.local.yaml`; merge at runtime.
  2. **Encrypt the local config and commit ciphertext** — rules travel with `git pull`, but every machine needs the decryption key.
- **Why human judgment:** This is a security-boundary choice about how identifying rules move between machines.
- **Blocked work:** Cleared. The split can be implemented.
- **Choice:** Option 1. Commit the generic config. Keep household custom terms and replacements in `redaction-config.local.yaml`. Copy that file privately when setting up another machine.
- **Rationale:** The repository can hold the system. Identifying strings stay on the machine, and a second machine only needs one private copy step after clone.
- **Tradeoffs:** This repository starts without the old combined config. A clone without the local overlay runs with generic detection only.
- **Reversibility:** Easy

### decision-H002: Python runtime for the transaction standardizer

- **Status:** Open
- **Decision type:** technical
- **Decision date:** 2026-12-06 11:06 (opened, not decided)
- **Context:** The standardizer plan (`transaction-standardizer-component/meta-docs/implementation-plan.md`) is stdlib-only and says "no Docker." The default `python3` on this Mac is pyenv 3.8.5, which is end-of-life. macOS 13.7.8 (22H730) supports Python 3.11. pyenv lists 3.11.7 as installable, the Xcode Command Line Tools are present (Apple clang 14.0.3), and OpenSSL 3 from Homebrew is at `/usr/local/opt/openssl@3`. The redactor image already runs Python 3.11 in Docker. `/usr/local/bin/python3` is broken (it points at a removed 3.6 framework).
- **Options:**
  1. **agent-suggested-option** **pyenv 3.11.7, local** — `pyenv install 3.11.7` with OpenSSL flags, then `pyenv local 3.11.7` in the component. A source build that takes several minutes, with no Xcode change. The plan stays as written (stdlib-only, no Docker).
  2. **Homebrew Python 3.11, local** — `brew install python@3.11`. Installs a prebuilt bottle with no compile. It sits outside pyenv's version list, so the component calls `python3.11` explicitly.
  3. **Dockerized standardizer** — a Python 3.11 image in the same style as the redactor (Dockerfile plus a wrapper script). Reproducible and consistent with the redactor, but it adds a build step and input/output mounts, slows the test loop, and reverses the plan's "no Docker" line.
- **Why human judgment:** Options 1 and 2 are the same runtime through different tooling, so the choice is how this Mac is managed. Option 3 changes the plan's stated architecture and adds operational cost. All three are reversible, but changing the runtime later changes the commands and the test setup.
- **Blocked work:** Running `standardize.py` and any tests. Not blocked: schema work, fixture authoring under `tests/fixtures/`, and the docs.
- **Choice:** Pending.
- **Rationale (suggested):** Option 1 keeps the plan unchanged, reuses the existing pyenv install, and needs no new tooling. Its cost is a few minutes of compile time.
- **Tradeoffs:** Option 1 depends on this Mac's toolchain, so another machine repeats the setup. Option 2 installs faster but splits Python management between pyenv and Homebrew. Option 3 is the most portable and the most work, and it adds a second container setup to the repo.
- **Reversibility:** Easy for options 1 and 2 (install and pin). Moderate for option 3, since it reverses the plan's architecture.

### decision-H001: Canonical transaction schema and the meaning of spent

- **Status:** Human approved
- **Decision type:** product
- **Decision date:** 2026-12-05 14:50
- **Context:** The working tree replaces the generator's `transactions.csv` schema. Added columns are `id`, `account`, and `currency`. `exception` is removed. `amount` is a signed decimal with no `$` or thousands separators: a credit increases that account, a debit decreases it, a negative income row is a reversal, and a positive expense row is a refund. `type=transfer` covers movement between owned accounts, including credit-card payments. The published months in `monthly-report.csv` (May–September) and `AGENTS.md` use a different rule: checking is the source of truth, a card payment is an expense, and the generator takes the absolute value of income and expense amounts. `build_monthly_summary.py` still requires `exception` and will reject the new header.
- **Options:**
  1. **agent-suggested-option** **Adopt the working-tree ledger** — One row per posted account movement. Income and spending are signed sums. A card payment is a transfer. A card purchase is an expense. Update `build_monthly_summary.py` and `AGENTS.md` in the same change so there is one definition of saved. Publish the next month on this definition only after each spending account, starting with the card, is in the log.
  2. **Keep the checking operating report** — Income, spent, and saved stay checking-only, and a checking card payment stays an expense. `id`, `account`, and `currency` may be stored for other accounts. Those rows stay out of the three totals.
  3. **Stage the cutover** — Accept the new columns and signed amounts in the schema now. Keep publishing the current checking definition until the card account is ingested, then switch once. Months need an explicit marker so the series does not silently mix the two definitions.
- **Why human judgment:** Both definitions answer “how much did we spend?” with different numbers. May–September were published from checking settlements. Whether later months must stay comparable, and whether card, brokerage, and bitcoin activity belong in the same saved figure, is a product call. `AGENTS.md` forbids a second definition of saved, so the choice cannot be left implied by the schema file.
- **Blocked work:** Cleared. The generator, classification rules, standardizer, and October can proceed under this choice. Which card payments are transfers is decision-A001.
- **Choice:** Option 1, with a per-card exception. Adopt the working-tree ledger: one row per account movement, signed income and spending, one definition of saved. A card payment is a transfer when that card’s individual transactions are in the log, and an expense when they are not.
- **Rationale:** Itemized purchases are the spending, so the checking payment that settles them is only a move between owned accounts. A card with no itemized export still has to count, and the payment is the only measure of that spending.
- **Tradeoffs:** Option 1 makes reversals and refunds correct and matches double-entry, and it breaks comparability with May–September unless those months are restated. Spending is wrong if a card payment is a transfer before the card’s purchases are in the log. Option 2 preserves the published series and leaves the working-tree schema describing a report the generator must not produce. Option 3 avoids a blank spending number during the gap and requires every published month to say which definition it uses.
- **Reversibility:** Moderate. The schema file is easy to edit. Restating published months, or living with a break in the series, is the costly part.

## Agent decisions

### decision-A002: Merge a sibling local overlay into the redaction config

- **Status:** Autonomous
- **Decision type:** technical
- **Decision date:** 2026-12-30 14:28
- **Context:** decision-H003 splits generic redaction settings from household-specific rules. The loader, tests, and Docker mounts need one merge rule.
- **Choice:** `load_config()` reads the requested YAML, then merges a sibling `*.local.yaml` when that file exists. List fields are concatenated. Docker Compose mounts the local overlay read-only. `scripts/redact-docker.sh` creates an empty overlay if the file is missing so the bind mount succeeds. Tests use synthetic replacement strings and do not depend on the household overlay.
- **Rationale:** A sibling overlay keeps the CLI simple, lets a clone run without household strings, and keeps tests independent of private local files.
- **Confidence:** High
- **Reversibility:** Easy

### decision-A001: Card-payment type follows the charges that payment settles

- **Status:** Autonomous
- **Decision type:** technical
- **Decision date:** 2026-12-05 14:50
- **Context:** decision-H001 classifies a card payment by whether that card’s individual transactions are in the log. A payment posted this month often settles charges from the previous statement cycle, and an export can contain some of those charges.
- **Choice:** A card payment is a transfer only when the purchases that payment settles are in the log. When those purchases are absent, or only some of them are present, the payment is an expense and the partial purchase rows are left out of spending.
- **Rationale:** The payment and the purchases it settles are two representations of the same spending. Counting both inflates spent. Counting neither, which happens when a payment becomes a transfer while the charges it covers were never exported, drops spent. Partial coverage uses the payment so the missing charges still count.
- **Confidence:** Medium
- **Reversibility:** Easy
