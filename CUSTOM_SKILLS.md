# AI-generated custom skills

AI Agent can stage a small reusable plugin when you ask it to learn a capability it does not already have. The `skill_forge` tool creates a single Python file under `custom_plugins/` beside the app; it does **not** edit the application source or enable the skill.

1. Ask AI Agent to add a specific reusable capability.
2. Restart the app after it reports the skill was staged.
3. Open **Controls → Plugins**. A generated entry is marked **CUSTOM** and starts **OFF**.
4. Review the source path shown in the plugin tooltip. Only switch the skill **ON** if you trust the code, then reconnect/restart before using it in the conversation.

Generated skills are limited to a small standard-library import allowlist and checked for syntax, plugin metadata, import restrictions, module-load side effects, dynamic execution, dunder access, and unbounded `while` loops. This is static validation, **not** a secure operating-system sandbox: an enabled plugin runs as ordinary Python with the permissions of the AI Agent process. Do not enable code you have not reviewed. Disabling a skill blocks execution immediately; the active conversation may keep its old tool declaration until the next reconnect. Creating a skill requires an app restart before it appears in the list.
