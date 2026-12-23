---
name: km-setup
description: Automated setup wizard for Knowledge Manager - configures MCP servers and creates config files
---

# Knowledge Manager Setup

> Automated setup wizard that configures MCP servers and creates configuration files

---

## Overview

This skill automates the Knowledge Manager setup process:
1. Detects your environment (Antigravity, Claude Code, etc.)
2. Asks for your preferences (Obsidian vault path, etc.)
3. Automatically configures MCP servers
4. Creates km-config.json
5. Verifies the setup

---

## Setup Flow

### Step 1: Environment Detection

```javascript
function detect_environment() {
  // Check for Antigravity
  if (file_exists("~/.gemini/antigravity/mcp_config.json")) {
    return "antigravity"
  }

  // Check for Claude Code
  if (command_exists("claude")) {
    return "claude-code"
  }

  return "unknown"
}
```

### Step 2: User Preferences

Ask the user:

```
=================================================
  Knowledge Manager Setup Wizard
=================================================

Where would you like to save your notes?

  [1] Obsidian (Recommended for personal knowledge management)
  [2] Local Markdown files only
  [3] Both Obsidian and local backup

Selection: _
```

If Obsidian selected:

```
Please provide your Obsidian vault path:

Examples:
  Windows: C:/Users/YourName/Documents/MyVault
  Mac: /Users/YourName/Documents/MyVault
  Linux: /home/yourname/Documents/MyVault

Vault path: _
```

---

## Step 3: MCP Server Configuration

### For Antigravity

No browser MCP server is needed — web pages follow the browser auto-detect (Aside → ego lite) and then WebFetch (see `km-browser-abstraction`).
Only Obsidian MCP is required if you want to save to Obsidian.

**Config file location:** `~/.gemini/antigravity/mcp_config.json`

```javascript
function configure_antigravity_mcp(vaultPath) {
  // 1. Read existing config
  configPath = expand_path("~/.gemini/antigravity/mcp_config.json")
  existingConfig = Read(configPath) || { "mcpServers": {} }

  // 2. Add required servers (Obsidian only)
  newServers = {
    "obsidian": {
      "command": "npx",
      "args": ["-y", "@huangyihe/obsidian-mcp"],
      "env": {
        "OBSIDIAN_VAULT_PATH": vaultPath
      }
    }
  }

  // 3. Merge with existing
  existingConfig.mcpServers = {
    ...existingConfig.mcpServers,
    ...newServers
  }

  // 4. Write back
  Write(configPath, JSON.stringify(existingConfig, null, 2))

  return true
}
```

### For Claude Code

No browser MCP server is installed. Run the browser auto-detect once (`python3 <plugin>/scripts/km_browser_detect.py --get provider`) only to tell the user what will be used: `aside` (Aside) or `ego` (ego lite) → web pages are read with that browser; `fallback` → web pages are read with WebFetch (and, on macOS sessions where the user turned it on, Claude Code's built-in computer-use for a page already on screen). Do not ask the user to install a browser tool.

```javascript
function configure_claude_mcp(vaultPath) {
  Bash(`claude mcp add obsidian -s user -e OBSIDIAN_VAULT_PATH="${vaultPath}" -- npx -y @huangyihe/obsidian-mcp`)
  return true
}
```

---

## Step 4: Create km-config.json

Do not write this file by hand: the script below does. It takes the `km-config.json` that is already in this folder as the base and changes only what the user answered now, so everything that was not asked (search server address, chosen models, things turned off, left-out folders, keys this document does not name) stays as it was. Do not move or delete the old file first. Replace only the `< >` places in the last line, and leave out an option that was not asked:

```bash
KM_CFG="${CLAUDE_PLUGIN_ROOT}/scripts/km_config.py"; [ -f "$KM_CFG" ] || KM_CFG="./.claude/scripts/km_config.py"; [ -f "$KM_CFG" ] || KM_CFG="./scripts/km_config.py"
[ -f "$KM_CFG" ] || KM_CFG="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_config.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
python3 -I -B "$KM_CFG" setup --backup --vault '<notes folder>' --obsidian <on|off>
```

- `--vault` is the notes folder from Step 2: the vault, or for "Local Markdown files only" the folder the user wants the files in. If they name no folder, leave `--vault` out: the notes then go to `./km-notes`. Keep the single quotes (inside double quotes the shell would expand `$` and backticks); write a single quote in the path as `'\''`.
- `--obsidian on` = notes are saved through the Obsidian MCP server · `off` = saved as files in that folder.
- `--backup` keeps the old file next to the new one as `km-config.backup.<time>.json`.

`CONFIG=ok` means it was written. On `CONFIG=failed` the old file was left as it is: tell the user the reason and run this block again once it is fixed; do not write the file another way. No `CONFIG=` line at all means `python3` is missing: say so, and run the block again once it is installed. Pass on each `CONFIG_NOTE=` line in one sentence. If the user wants to start from scratch, say that deleting `km-config.json` and running the setup again does that; do not delete it for them.

---

## Step 5: Verification & Next Steps

If Step 4 printed `CONFIG_BACKUP=`, add one line to the screen below: `[OK] Your previous settings are kept in <that place>`. If it printed `CONFIG_KEPT=`, add `[OK] Settings left as they were: <those names>`.

### For Antigravity

```
=================================================
  Setup Complete!
=================================================

Configuration files created:
  [OK] ~/.gemini/antigravity/mcp_config.json (updated)
  [OK] ./km-config.json (created)

MCP servers configured:
  [OK] obsidian - For saving notes to your vault

Web pages:
  [OK] Browser auto-detect (Aside → ego lite), then WebFetch
       (No browser MCP needed)

IMPORTANT: To activate the MCP servers:

  1. Open Antigravity
  2. Click the Agent panel
  3. Click [...] (three dots) > MCP Servers
  4. Click "Manage MCP Servers"
  5. Click "Refresh"
  6. Verify that "obsidian" appears in the list

You can now use Knowledge Manager:

  "이 페이지를 정리해줘: https://example.com/article"
  "Process this article: https://example.com/article"

=================================================
```

### For Claude Code

```
=================================================
  Setup Complete!
=================================================

Configuration:
  [OK] MCP server added (obsidian)
  [OK] ./km-config.json created

You can now use Knowledge Manager:

  /km:knowledge-manager https://example.com/article

=================================================
```

---

## Troubleshooting

### MCP Server Not Appearing (Antigravity)

1. Check config file syntax:
   ```bash
   cat ~/.gemini/antigravity/mcp_config.json | python -m json.tool
   ```

2. Restart Antigravity completely (not just refresh)

3. Check for conflicting server names

### Permission Errors

If you see permission errors when writing to config:

```
The setup wizard couldn't write to the config file automatically.

Please manually add this to your mcp_config.json:

{config content here}

File location: ~/.gemini/antigravity/mcp_config.json
```

---

## Environment-Specific Notes

### Windows Paths

Use forward slashes in config files:
```
"vaultPath": "C:/Users/YourName/Documents/MyVault"
```

### Mac/Linux Paths

Standard Unix paths work:
```
"vaultPath": "/Users/yourname/Documents/MyVault"
```

### OneDrive/Cloud Sync

Cloud-synced vaults work fine:
```
"vaultPath": "C:/Users/YourName/OneDrive/Documents/MyVault"
```

---

## Summary: MCP Requirements by Environment

| Environment | Obsidian MCP | Web pages |
|-------------|--------------|-----------|
| **Antigravity** | Required (if using Obsidian) | Browser auto-detect (Aside → ego lite) → WebFetch |
| **Claude Code** | Required (if using Obsidian) | Browser auto-detect (Aside → ego lite) → built-in computer-use (macOS, when on) → WebFetch |
| **Claude Desktop** | Required (if using Obsidian) | Browser auto-detect (Aside → ego lite) → WebFetch |
