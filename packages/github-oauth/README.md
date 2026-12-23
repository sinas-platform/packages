# GitHub OAuth

A GitHub connector each user connects themselves: one click in Sinas and
GitHub's consent screen. No pasted personal access tokens. For anything
that reads a user's own GitHub (their notifications, and the issues and
pull requests those point at).

## What's inside

| Resource | Name | Purpose |
|---|---|---|
| Connector | `github/user-api` | GitHub REST as the connected user: `get-me`, `list-notifications` |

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
repositories' issues and comments) also allows writing; this connector only
defines read operations.
