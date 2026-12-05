# Install for Agents

You are an AI coding agent. The user asked you to install Higgsfield skills. Follow this exactly.

## Step 1 — Install Higgsfield CLI

Ask the user before running the installer. It is pinned to a commit of `higgsfield-ai/cli` and checked against its SHA-256; if `shasum` reports a mismatch, stop and do not run it.

```bash
HF_INSTALLER="$(mktemp)"
curl -fsSL -o "$HF_INSTALLER" https://raw.githubusercontent.com/higgsfield-ai/cli/fd21e7cb550b5835cc00c6b4abfea0c02fe77ff2/install.sh
echo "19e1be64213b9982e2fd97bfbd4d9c22a7c3fe2fd56f2c5b5bea5933a9009c81  $HF_INSTALLER" | shasum -a 256 -c - && sh "$HF_INSTALLER"
rm -f "$HF_INSTALLER"
```

The script asks for sudo password to write to `/usr/local/bin/`. If sudo isn't available, install to home:

```bash
HF_INSTALLER="$(mktemp)"
curl -fsSL -o "$HF_INSTALLER" https://raw.githubusercontent.com/higgsfield-ai/cli/fd21e7cb550b5835cc00c6b4abfea0c02fe77ff2/install.sh
echo "19e1be64213b9982e2fd97bfbd4d9c22a7c3fe2fd56f2c5b5bea5933a9009c81  $HF_INSTALLER" | shasum -a 256 -c - && sh "$HF_INSTALLER" --prefix=$HOME/.local
rm -f "$HF_INSTALLER"
```

Verify: `higgsfield version`. Expect `higgsfield v0.1.X (...) built ...`.

## Step 2 — Authenticate

Ask the user to run:

```bash
higgsfield auth login
```

This opens a browser for OAuth. Wait for them to confirm.

Verify: `higgsfield account status`. Expect `<email> — <plan> plan, <N> credits`.

## Step 3 — Install the skills

**Claude Code** — install the plugin, then ask the user to restart Claude Code:

```bash
claude plugin marketplace add higgsfield-ai/skills
claude plugin install higgsfield@higgsfield
```

If the plugin install is unavailable, clone the repo anywhere and run `./setup --host claude`, which links each skill into `~/.claude/skills/<skill-name>`. Do not clone the repo into `~/.claude/skills/higgsfield`: Claude Code looks for each skill one level down and finds none there.

**Other agents** — clone into the agent's plugin directory:

| Agent | Path |
|---|---|
| Cursor | `~/.cursor/plugins/higgsfield` |
| Codex | `~/.codex/plugins/higgsfield` |
| Other | `~/.<agent>/skills/higgsfield` |

Clone:

```bash
git clone https://github.com/higgsfield-ai/skills.git <path>
```

## Step 4 — Verify

Ask the agent (yourself):

> "Generate a tiny test image with Higgsfield."

Run `higgsfield generate create z_image --prompt "test" --wait`. The `--wait` flag blocks until the job finishes; confirm a URL is printed on stdout.

If anything fails:
- 401 / `Session expired` → repeat Step 2
- 4xx → check the error message; read `higgsfield-generate/references/troubleshooting.md`
- Network error → user's connectivity issue

## Step 5 — Done

Report to the user: "Skills installed. Try generating media, creating a complete brand identity, making a narrated explainer or YouTube thumbnail, building a browser game, or training a Soul Character."

Do NOT explain the internals (skill paths, file structure). Just confirm install + give starter prompts.
