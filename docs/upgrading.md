# Updating

[Back to the README](../README.md)

## Get the latest version

Claude Code doesn't update this plugin by itself unless you tell it to. In a terminal, outside
Claude Code:

```
claude plugin marketplace update checked-plans
claude plugin update checked-plans@checked-plans
```

The first fetches the marketplace's latest copy, and the second updates the plugin from it. The new
version loads in your next session, or after `/reload-plugins` in one that's open.

**Inside Claude Code,** `/plugin marketplace update checked-plans` does the first, and **Update now**
on the plugin in `/plugin`'s **Installed** tab does the second.

**To have it update by itself,** run `/plugin`, pick `checked-plans` on the **Marketplaces** tab and
choose **Enable auto-update**. Every commit to this repo's `main` branch is a new version.

After an update, check the [changelog](../CHANGELOG.md). Your `~/notes` is never changed by an update,
so compare your templates with [`notes-starter/`](../notes-starter/) if a note starts failing its
check. If you copied the [deny list](../hooks/user-deny.json) into your settings, copy it again when
it changes.

## Moving from an old install

**Linked into `~/.claude`.** `ls -l ~/.claude` shows any of `skills`, `hooks` or `agents` with an arrow
into this repo. Remove each such link with `rm ~/.claude/<name>`, with no slash at the end. Left in
place, they define every command twice, and their steps are no longer pre-approved. Then
[install the plugin](../README.md#install).

**Installed as `claude-skills`,** the plugin's name before 2026-10-01. Remove it and its marketplace,
then install it again under the new name:

```
/plugin uninstall claude-skills@claude-skills
/plugin marketplace remove claude-skills
```

It was renamed because Claude Code now rejects plugin names that start with `claude-`.
