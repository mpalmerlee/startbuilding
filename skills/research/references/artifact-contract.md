# Run artifact contract

Store transient workflow state under `.startbuilding/runs/<work-id>/`. The work ID must be a short,
lowercase, hyphenated identifier. A new run never reuses an existing run directory: if the chosen
work ID already exists, append the next free numeric suffix, such as `-2`, then `-3`, and so on.
Whether to ignore or version `.startbuilding/runs/` is the repository owner's choice; do not add it
to `.gitignore` or suggest adding it.

## Files

- `request.md`: the original research question plus only clarifications relevant to the run.
- `findings.md`: exact initial Researcher output.
- `critique.md`: exact initial Skeptic output.
- `recommendation.md`: exact initial Merger output.
- `state.json`: machine-readable stage, pointers, and revision history.

Never overwrite completed evidence. A repeated stage uses the next available numeric suffix, such
as `findings-2.md`, `critique-2.md`, or `recommendation-2.md`, and updates the corresponding current
pointer.

## State schema

Create state with this minimum shape and preserve unknown fields whenever it is updated:

```json
{
  "version": 1,
  "workId": "short-work-id",
  "stage": "intake",
  "currentFindings": null,
  "currentCritique": null,
  "currentRecommendation": null,
  "createdAt": "2026-01-01T00:00:00Z",
  "updatedAt": "2026-01-01T00:00:00Z"
}
```

Timestamps use UTC RFC 3339 format. Paths are repository-relative, use forward slashes, and must
not traverse outside the repository.

## Resume selection

1. If the user names a work ID or run directory, use only that run.
2. Otherwise inspect nonterminal runs.
3. If exactly one nonterminal run exists, present its path and current stage before resuming it.
4. If zero runs match, start a new run only when the user supplied a new research question.
5. If multiple runs match, list their work IDs and stages and ask the user to choose. Do not guess.

Read `request.md`, `state.json`, and every artifact named by a current pointer before selecting the
next transition.

## Data handling

Never store credentials, tokens, environment-file contents, secret values, or unrelated chat text.
Do not copy command output wholesale when a concise result is sufficient. Run state is local and
transient by default.

The request, any ticket text it includes, and specialist results are handled one value at a time.
When the text holds a value that looks like a secret and the Coordinator can isolate it, such as a
signed URL in an image, link, or citation, persist the text with that value replaced by
`[omitted: possible secret value]`. For an image or link, omit the whole destination. Keep the
surrounding text and the alt or link text. If that alt or link text itself looks like a secret,
replace it with the same marker and count it in the `Omitted:` line. Judge a value by its shape,
such as signature, token, or credential query parameters or credentials embedded in a URL, never by
its hostname or the tool that posted it. Put the marker in place before the value reaches any file,
log, artifact, or agent message: never write the raw text and edit it afterward, and never repeat
the value. At the end of `request.md`, or directly above a specialist result's closing `Status:`
line, add the line `Omitted: <n> possible secret value(s).` These are the only changes allowed to a
specialist's exact output. Name each affected artifact and its omission count in the message that
presents the recommendation, never the value, so the user can decide whether a credential needs
rotating.

If the Coordinator cannot isolate the value, such as text that pastes environment-file contents or
weaves a secret through its sentences, do not write that text. Stop with a blocker that names the
location, never the value. Omitting a value never permits storing it anywhere.
