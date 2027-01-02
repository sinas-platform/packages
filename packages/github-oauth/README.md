# GitHub OAuth

A GitHub connector each user connects themselves: one click in Sinas and
GitHub's consent screen. No pasted personal access tokens. For anything
that works with a user's own GitHub: their notifications, the issues and
pull requests they reach, and reviewing pull requests as them.

## What's inside

| Resource | Name | Purpose |
|---|---|---|
| Connector | `github/user-api` | GitHub REST as the connected user (13 operations, below) |

## Operations

| Operation | Does |
|---|---|
| `get-me` | The connected user |
| `list-notifications` | Their notifications, newest first |
| `list-pulls` | A repo's pull requests (state, head, base, sort) |
| `get-pull` | One pull request: branches, head SHA, mergeability, requested reviewers, counts |
| `list-pull-files` | Changed files, each with its unified diff in `patch` |
| `list-pull-commits` | The pull request's commits |
| `list-pull-reviews` | Reviews with reviewer, state and body |
| `list-pull-review-comments` | Inline review comments on lines of the diff |
| `list-issue-comments` | Conversation comments on a pull request or issue |
| `search-issues` | Issue and pull request search with GitHub qualifiers |
| `get-file-content` | A file or directory at a branch, tag or commit (base64 content) |
| `create-review` | **Write.** Submit a review: `APPROVE`, `REQUEST_CHANGES` or `COMMENT`, with body and single-line inline comments |
| `comment-on-issue` | **Write.** Post a conversation comment on a pull request or issue |

Reads are named `get-`, `list-` and `search-`; the two writes are not, so
an agent that auto-approves reads by verb still asks before it reviews or
comments. To keep an agent read-only, leave the writes out of its
`enabledConnectors` operations.

The names and parameters match the pasted-token
[`github/rest-api`](../github/) connector where both have an operation
(`issueNumber` and `pullNumber` are path parameters; `issueNumber` of a
pull request is its number).

There is no whole-PR diff operation: GitHub serves that only for a
`application/vnd.github.diff` Accept header, and a connector sends one
Accept header for all its operations. `list-pull-files` gives the same
diff per file.

## Install

1. On GitHub, create an **OAuth App** (Settings → Developer settings → OAuth
   Apps, or under your organization). Authorization callback URL:
   `https://<DOMAIN>/auth/connectors/oauth/callback`.
2. Install this package:

| Variable | Type | Value |
|---|---|---|
| `GITHUB_OAUTH_CLIENT_ID` | text | The OAuth App's client ID |
| `GITHUB_OAUTH_CLIENT_SECRET` | secret | The OAuth App's client secret |

Each user then clicks **Connect** on `github/user-api`. Any GitHub user can
authorize an OAuth App; for repositories of an organization that restricts
OAuth App access, an organization owner approves the app once.

## Why an OAuth App, not a GitHub App

The notifications API accepts OAuth App and classic tokens, not GitHub App
user tokens. OAuth App scopes are coarse: `repo` (needed to read private
repositories' issues and comments) also allows writing. The connector
defines two writes, `create-review` and `comment-on-issue`, and nothing that
merges, pushes, closes or deletes.
