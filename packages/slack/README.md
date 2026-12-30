# Slack

> ⚠️ **Inbound events are experimental / parked.** They work and are live-tested, but unlike the other integrations they need two handler functions (Slack's URL-verification handshake and bot-echo filtering). That part stays parked until the platform grows declarative webhook filters + handshake support, at which point the functions disappear. The connectors (bot and user token) are not affected.

Slack integration for Sinas via a bot token: post messages and thread replies, read and summarize channels, DM users, react — plus **inbound events** (requires Sinas ≥ 0.4.0): @mention the bot or DM it, and `slack/assistant` answers in-thread with per-thread conversation memory.

Since 0.2.0 it also has two read-only **user-token** connectors (requires Sinas ≥ 0.5.0). They act as one Slack user, so they see what that person sees: their DMs, group DMs, every channel they are in, and search. A bot token can't do that. Pipelines can run per user over them (`perUser`). 

## What's inside

| Resource | Name | Purpose |
|---|---|---|
| Connector | `slack/web-api` | Bot token: chat.postMessage/update, conversations list/history/replies/join/open, users, reactions, permalinks (11 operations) |
| Connector | `slack/user-api` | User token via per-user OAuth (Connect button). Read-only: auth.test, users.conversations, conversations info/history/replies, search.messages, permalinks, users (9 operations). Needs Sinas on an HTTPS URL. |
| Connector | `slack/user-token-api` | The same 9 operations with a user token each person pastes as their private Secret `SLACK_USER_TOKEN`. Works on `http://localhost`. |
| Connector | `slack/user-write-api` | Posts **as the user** with the same private Secret: `post-message` (chat.postMessage, thread replies) and `update-message` (chat.update, own messages only), plus `auth-test` to check the token's scopes. No delete. Needs the user scope `chat:write`. |
| Connector | `slack/user-write-oauth-api` | The same three operations over per-user OAuth: each user clicks **Connect** and approves `chat:write`; no pasted token. Needs Sinas on HTTPS. |
| Skill | `slack/formatting` | mrkdwn (≠ markdown), mentions, threading semantics, `ok:false` error handling |
| Agent | `slack/assistant` | Post, thread-reply, summarize channels/threads, DM; answers inbound mentions/DMs |
| Function | `slack/events_handler` | Fast Events API receiver: challenge echo, bot/loop filtering, enqueue (raw-mode webhook at `slack/events`) |
| Function | `slack/process_event` | Async processor: invokes the assistant per channel+thread, posts the reply back |

## Prerequisites (Slack app, one-time)

The quickest way: at [api.slack.com/apps](https://api.slack.com/apps) choose **Create New App → From a manifest**, pick the workspace and paste [`app-manifest.yaml`](app-manifest.yaml). It sets up the bot scopes and the user scopes below, with token rotation off. Then:

1. **Install to Workspace** and copy the Bot User OAuth Token (`xoxb-...`) and, for the user-token connectors, the User OAuth Token (`xoxp-...`) from **OAuth & Permissions**.
2. Invite the bot to private channels it should read (`/invite @yourbot`); it can join public channels itself.

By hand instead: create the app from scratch, add these **Bot Token Scopes** under **OAuth & Permissions**: `chat:write`, `channels:read`, `channels:history`, `channels:join`, `groups:read`, `groups:history`, `im:write`, `im:read`, `im:history`, `users:read`, `reactions:write`, `app_mentions:read` (for the `app_mention` event), and the user scopes in [step 1](#1-add-user-scopes-to-the-slack-app) below.

### With Sinas on HTTPS

The manifest leaves out what Slack only accepts on a reachable HTTPS URL. For per-user OAuth (`slack/user-api`) and inbound events, add to the manifest before pasting it (or later under **App Manifest**):

```yaml
oauth_config:
  redirect_urls:
    - https://<your-sinas-domain>/auth/connectors/oauth/callback
settings:
  event_subscriptions:
    request_url: https://<your-sinas-domain>/webhooks/slack/events
    bot_events:
      - app_mention
      - message.im
```

Slack checks the events URL when it saves, so install this package first.

## Install

| Variable | Type | Value |
|---|---|---|
| `SLACK_BOT_TOKEN` | secret | The `xoxb-...` bot token |
| `SLACK_CLIENT_ID` | text | The app's Client ID (Basic Information). Required since 0.2.0, also when you only paste user tokens |
| `SLACK_CLIENT_SECRET` | secret | The app's Client Secret. Optional; the OAuth connectors (`slack/user-api`, `slack/user-write-oauth-api`) need it to finish Connect |

Upgrading from 0.1.0: the bot connector, agent, functions and webhook are unchanged. The upgrade asks for `SLACK_CLIENT_ID`.

## Reading as a user (user token)

### 1. Add user scopes to the Slack app

Already done if you created the app from [`app-manifest.yaml`](app-manifest.yaml). Otherwise, **OAuth & Permissions → User Token Scopes**: `channels:history`, `channels:read`, `groups:history`, `groups:read`, `im:history`, `im:read`, `mpim:history`, `mpim:read`, `users:read`, `search:read`. Then **Reinstall to Workspace**.

Leave **token rotation** off. Sinas reads the user token from `authed_user` in Slack's code exchange, but a rotated token's refresh answer has a different shape, so refresh would fail.

### 2a. Per-user OAuth (`slack/user-api`): Sinas on HTTPS

Slack accepts only HTTPS redirect URLs. In the Slack app, **OAuth & Permissions → Redirect URLs**: add `https://<your-sinas-domain>/auth/connectors/oauth/callback`. Each user then clicks **Connect** on `slack/user-api` in the Sinas console.

The connector asks for the scopes through Slack's `user_scope` parameter (baked into `authorizeUrl`; Slack's `scope` parameter is for bot scopes) and reads the token with `tokenResponsePaths` (`authed_user.access_token`, `ok` as the success flag).

### 2b. Pasted user token (`slack/user-token-api`): any Sinas, including localhost

Use this when Sinas runs on `http://localhost` (Slack refuses the redirect URL) or for a quick single-user setup.

1. After installing the app with user scopes, copy the **User OAuth Token** (`xoxp-...`) from **OAuth & Permissions**. Slack shows it to the person who installed the app; other people install the app themselves to get their own.
2. In Sinas, each user creates a **private** Secret named `SLACK_USER_TOKEN` with their own token.

Never create a *shared* `SLACK_USER_TOKEN`: everyone would then read Slack as that token's owner. Without one, a user who has stored no token gets a clear "not set up" error instead.

### Pipelines over a user connector

Set `perUser: {connector: slack/user-token-api}` (or `slack/user-api`) on a pipeline to run it once per person who has stored a token (or connected). Each run executes as that person, with their token. Calls through `slack/user-token-api` and `slack/user-api` stay read-only: no operation posts, edits or deletes. Posting is in `slack/user-write-api`, below.

### Rate limits

`search.messages` is Tier 2 (about 20 calls a minute), `conversations.history` and `conversations.replies` Tier 3 (about 50). Slack applies much lower limits for history and replies (1 call a minute, 15 messages) to new apps that are distributed commercially outside the Marketplace; an app installed only in your own workspace is not affected. A poller that wants everything new should prefer one `search.messages` call over walking every conversation.

## Posting as a user (`slack/user-write-api`)

`slack/user-write-api` posts with the user's own token, so messages appear under their name, not the bot's. It uses the same private Secret `SLACK_USER_TOKEN` as `slack/user-token-api`.

| Operation | Tool name agents see | Slack method |
|---|---|---|
| `auth-test` | `connector__slack__user-write-api__auth-test` | `auth.test`: posts nothing. Use it to check readiness: the `x-oauth-scopes` response header must include `chat:write` |
| `post-message` | `connector__slack__user-write-api__post-message` | `chat.postMessage`: `channel`, `text` (mrkdwn), optional `thread_ts`; `reply_broadcast` stays false unless the user asks |
| `update-message` | `connector__slack__user-write-api__update-message` | `chat.update`: `channel`, `ts`, `text`. Slack only lets a user edit their own messages |

There is no delete operation, and the connector never retries (`maxAttempts: 1`), so a timeout can't post twice.

### Why a separate connector

Read and write are different connectors so that giving an agent read never gives it write. An agent's `enabledConnectors` lists connectors and operations: an agent with only `slack/user-token-api` (or `slack/user-api`) can read everything the user can see but has no tool that posts. Posting is a deliberate, separate grant.

### Hold every post for the person

An agent that gets `slack/user-write-api` should ask before each call. Add a tool-approval rule, so Sinas holds every post or edit until the person approves it:

```yaml
agents:
  - namespace: my
    name: slack-drafter
    enabledConnectors:
      - connector: slack/user-token-api
      - connector: slack/user-write-api
        operations: [post-message, update-message]
    toolApprovals:
      rules:
        - match: "connector__*__user-write-api__auth-test"
          action: auto
        - match: "connector__*__user-write-api__*"
          action: ask
```

`toolApprovals` rules are globs over the tool name, first match wins, so the harmless `auth-test` runs without a prompt and everything else in the connector is held. Note that "always allow" on an approval prompt stops asking for that tool for the rest of that chat; leave it unclicked if every post should be checked.

### Add the scope

The read scopes are not enough: the token needs `chat:write` as a **user** scope.

1. In the Slack app, **OAuth & Permissions → User Token Scopes**: add `chat:write` (or uncomment it in [`app-manifest.yaml`](app-manifest.yaml) under **App Manifest**).
2. **Reinstall to Workspace** and approve.
3. Copy the **User OAuth Token** (`xoxp-...`) again and replace the value of your private Secret `SLACK_USER_TOKEN` in Sinas. Slack may keep the same token string, but replacing it makes sure the stored token carries the new scope.

### Over OAuth instead (`slack/user-write-oauth-api`)

`slack/user-write-oauth-api` has the same operations (`auth-test`, `post-message`, `update-message`; tool names `connector__slack__user-write-oauth-api__…`), but each user connects it with OAuth instead of storing a token, like `slack/user-api`. Its authorize URL asks only for the user scope `chat:write`, so reading and posting stay separate grants: someone can connect reading without ever allowing posts.

1. In the Slack app, add the user scope `chat:write` (above) and the redirect URL `https://<your-sinas-domain>/auth/connectors/oauth/callback` if it isn't there yet.
2. Set the package's `SLACK_CLIENT_SECRET` (the app's Client Secret, Basic Information) if you left it empty: Connect can't finish without it. Reinstall the package with it, or update the variable.
3. Each user clicks **Connect** on `slack/user-write-oauth-api` in the Sinas console and approves posting.
4. Point the agent and its approval rules at `slack/user-write-oauth-api`; the globs above (`connector__*__user-write-api__*`) don't match it, so write them for `user-write-oauth-api`.

Without the scope, `post-message` answers `ok: false` with `missing_scope`.

Only a pasted-token variant exists. A per-user OAuth write connector would need its own **Connect** (Sinas keeps OAuth tokens per connector) and Sinas on HTTPS; it isn't included yet.

## Example prompts

- *"Summarize what happened in #incidents today"*
- *"Post the release notes to #engineering as a thread under the pinned message"*
- *"DM Sam that the deploy is done"*
- *"React ✅ to the last message in #standup"*

## Enabling inbound events (Slack app config)

1. Install the package (needs Sinas ≥ 0.4.0 for raw-mode webhooks), which creates the webhook at `https://<your-sinas-domain>/webhooks/slack/events`.
2. In the Slack app: **Event Subscriptions → Enable**, set that URL as the Request URL — the handler echoes the `url_verification` challenge and Slack will show *Verified*.
3. Subscribe to bot events: `app_mention`, `message.im`. Reinstall the app if Slack asks.

The handler enqueues processing and returns within Slack's 3-second deadline; `$.event_id` dedup absorbs Slack's retries; bot messages and subtypes are filtered to prevent reply loops. Only @mentions and DMs reach the agent — plain channel chatter does not.

## Known limitations

- **No request-signature verification**: the webhook runtime doesn't expose headers, so `X-Slack-Signature` can't be checked. The endpoint's obscurity plus event filtering is the current mitigation; treat the webhook URL as a secret.
- **No message search with the bot token**: `search.messages` needs a user token; use `slack/user-api` or `slack/user-token-api`.
- `slack/user-api` (OAuth) is checked against Sinas's schema and the token-exchange code, but has not been run against Slack end to end: that needs Sinas on HTTPS.
- Message deletion is deliberately not exposed.
