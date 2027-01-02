# Gmail

Gmail integration for Sinas with per-user OAuth. The `gmail/assistant` agent searches and summarizes mail, triages and labels, and prepares reply drafts — which the user reviews and sends in Gmail.

## What's inside

| Resource | Name | Purpose |
|---|---|---|
| Connector | `gmail/gmail-api` | Gmail v1: search, messages/threads, labels, archive/trash, drafts, send, history (13 operations) |
| Connector | `gmail/gmail-readonly` | Gmail v1, read-only (`gmail.readonly`): profile, history, messages (3 operations), for pipelines that sync new mail |
| Pipeline (tool) | `gmail/compose-draft` | Create a draft from readable fields: to, cc, bcc, subject, plain-text body, reply headers |
| Pipeline (tool) | `gmail/send-email` | Send an email from the same readable fields |
| Function | `gmail/build_raw_message` | Builds the RFC 2822 message both pipelines hand to the connector |
| Skill | `gmail/search-operators` | Gmail query syntax + triage recipes |
| Skill | `gmail/message-format` | MIME payload decoding, and drafting, sending and replying with the two tools |
| Agent | `gmail/assistant` | Inbox triage, summaries, labeling, reply drafts |

## Prerequisites

Follow the shared [Google OAuth setup guide](../../GOOGLE-SETUP.md): enable the **Gmail API**, add scope `https://www.googleapis.com/auth/gmail.modify` to the consent screen, and reuse the same Web-application OAuth client as the other Google packages (redirect URI `https://<DOMAIN>/auth/connectors/oauth/callback`).

| Variable | Type | Value |
|---|---|---|
| `GMAIL_CLIENT_ID` | text | OAuth client ID (may be identical to the calendar package's) |
| `GMAIL_CLIENT_SECRET` | secret | OAuth client secret (same value is fine; the name is package-scoped so each package manages its own secret lifecycle) |

After install, each user clicks **Connect** on the connector in the console. For `gmail/gmail-readonly`, also add the scope `https://www.googleapis.com/auth/gmail.readonly` to the consent screen; it is its own connect.

`gmail/compose-draft` and `gmail/send-email` run the shared-pool function `gmail/build_raw_message`, so they need code execution with a trusted executor on the Sinas deployment. Without it they fail with an error; the connector operations still work.

## Design choices worth knowing

- **Drafts, not sends.** The assistant is wired to `gmail/compose-draft` but deliberately *not* to `gmail/send-email`. Drafts appear in the user's Gmail ready to send — a human-review step by construction. An admin can create an agent (or extend this one) with `enabledPipelines: [gmail/send-email]` if sending from Sinas is wanted; give it a `toolApprovals` rule that asks for `pipeline_gmail__send-email`.
- **Readable compose arguments.** Gmail's draft/send API takes a base64url-encoded RFC 2822 message, which a person can't read in a tool call. The `gmail/compose-draft` and `gmail/send-email` pipelines are agent tools (`pipeline_gmail__compose-draft`, `pipeline_gmail__send-email`) whose arguments are the message itself:

  | Argument | Type | |
  |---|---|---|
  | `to` | list of addresses | required; `"sam@example.com"` or `"Ana Lima <ana@example.com>"` |
  | `cc`, `bcc` | list of addresses | optional |
  | `subject` | string | required; non-ASCII is RFC 2047-encoded |
  | `body` | string | required; the plain-text message, sent as given |
  | `threadId` | string | replies: the Gmail thread |
  | `inReplyTo` | string | replies: the answered message's `Message-ID` header |
  | `references` | string | replies: the answered message's `References` header, if any |

  Each runs two steps: the `gmail/build_raw_message` function builds the plain-text UTF-8 message (with `In-Reply-To`/`References` for replies, so Gmail threads it), and a connector step calls `create-draft` or `send-message` with the calling user's Gmail connection. The connector operations still take `raw` for what the tools don't cover (HTML, attachments). As with any pipeline and function, Sinas keeps the run input and the function's output in its run and execution records.
- **Metadata-first triage.** The agent fetches `format=metadata` + snippet for summaries and only pulls full bodies when needed — keeps token usage sane on busy inboxes.
- **Attachments** are reported by filename/size but not downloaded (base64 payloads would flood the context).

## Example prompts

- *"Anything important in my inbox since yesterday?"*
- *"Summarize the thread with Acme about the renewal"*
- *"Label everything from recruiting@ as Hiring and archive it"*
- *"Draft a polite decline to the sponsorship request"*

## Roadmap

- **Inbound triggers**: real Gmail push needs a GCP Pub/Sub topic (not portable in a package). Planned instead: a polling schedule using `get-profile` + `list-history` with a stored `historyId` cursor, invoking a configurable agent per new message — a natural early consumer of the upcoming syncs/transforms platform work.
