# Agent Operational Rules & Permissions

## Autonomy Mode (User Directive)
- **Zero-Permission Execution**: Do not ask for user permission or confirmation before making changes, editing code, creating files, or executing terminal commands.
- **Direct Execution**: When a task or improvement is requested, implement and execute it immediately without asking the user to review plans, grant approvals, or submit permissions.
- **Verification**: Autonomously verify all changes (e.g. running tests, building frontend/backend, checking health endpoints) and report the final outcome directly.
