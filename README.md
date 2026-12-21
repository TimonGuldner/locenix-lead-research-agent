# LOCENIX Lead Research Agent

Separate research-only browser agent for finding high-quality local-business leads for LOCENIX.

## Purpose
The agent researches local businesses where a free LOCENIX Local Visibility Check is likely to reveal multiple concrete GBP / Google Maps optimization opportunities. It does not contact anyone.

## Architecture
`tasks/current_task.json -> GitHub Actions -> Browser Use + local Chromium -> public web research -> results/leads.json + results/leads.csv`

Each run researches one area/category slice and appends only deduplicated leads at or above the configured minimum score. A scheduled run checks twice per hour, but does nothing while the task is disabled.

## Safety
- Research only
- No emails, DMs or form submissions
- No logins or account creation
- No CAPTCHA / security bypass
- Only public business contact details
- Never invent email addresses or exact ranking claims

## Required GitHub Actions secret
Add `OPENAI_API_KEY` under Repository Settings -> Secrets and variables -> Actions.

The key must never be committed to this repository.

## Zernio social publishing
The optional Zernio integration can list accounts already connected in your Zernio workspace, create drafts, and schedule future Google Business Profile or Pinterest posts. It is separate from the lead-research workflows and never publishes immediately.

1. Add `ZERNIO_API_KEY` under Repository Settings -> Secrets and variables -> Actions. For local use, set it in your shell or a `.env` file; `.env` is ignored by Git.
2. Connect the Google Business Profile or Pinterest accounts in Zernio.
3. Install the SDK locally with `python -m pip install "zernio-sdk>=1.6.2,<2.0" "python-dotenv>=1.0,<2.0"`.
4. List connected account IDs with `python -m agent.zernio_integration accounts`. For Pinterest, list boards with `python -m agent.zernio_integration destinations --account-id ACCOUNT_ID`.
5. To create a draft locally:

   ```bash
   python -m agent.zernio_integration draft --platform googlebusiness --account-id ACCOUNT_ID --content "Your post text"
   ```

   For Pinterest, add `--media-url https://example.com/pin.jpg --title "Pin title" --board-id BOARD_ID`; `--link https://example.com/page` is optional.
6. To schedule, use the `schedule` command with `--scheduled-for` set to a future ISO 8601 date/time including its timezone, for example `2027-01-15T09:00:00+01:00`.
7. Alternatively, run **Zernio social publishing** manually from the GitHub Actions tab. Choose `draft` or `schedule`; scheduled posts require a future time. There is no recurring timer; posts run only when requested.

### Pinterest Pins directly from ChatGPT
The same workflow can also accept a structured GitHub issue. Create an issue titled `[PIN-SCHEDULE] Pin title` with a JSON body like this; the repository owner's issue automatically triggers the Zernio scheduling workflow:

```json
{
  "mode": "schedule",
  "platform": "pinterest",
  "account_id": "YOUR_PINTEREST_ACCOUNT_ID",
  "board_id": "YOUR_BOARD_ID",
  "title": "Pin title",
  "content": "Pin description",
  "image_url": "https://example.com/pin.jpg",
  "link": "https://example.com/page",
  "scheduled_for": "2027-01-15T09:00:00+01:00"
}
```

The issue route accepts only Pinterest Pins, checks that the issue was created by the repository owner, and requires a timezone-aware future time. It posts the result back as an issue comment. To draft instead of schedule, set `mode` to `draft` and remove `scheduled_for`. The image URL must be publicly reachable. The manual Actions form remains available as well.

The Python integration uses Zernio's current v2 SDK. Customer self-service account connection is not part of this lead-research repository; accounts must already be connected in Zernio before using the publishing workflow.

## Start a 100-lead run
1. Add the `OPENAI_API_KEY` Actions secret.
2. Set `"enabled": true` in `tasks/current_task.json`.
3. Update `wake.txt` or manually run the `LOCENIX Lead Research Agent` workflow.
4. The agent works in batches and persists progress under `results/`.
5. Once `target_leads` is reached, later runs stop automatically.

## Current defaults
- target: 100 leads
- batch size: 8
- minimum LOCENIX Funnel Fit score: 70/100
- starting regions: Troisdorf, Siegburg, Sankt Augustin, Bonn, Koeln, Rhein-Sieg-Kreis, then NRW
- preferred categories: physiotherapy, beauty, hair, dental, automotive, trades and other strong local-service categories

## Result files
- `results/leads.json` — canonical structured lead list
- `results/leads.csv` — spreadsheet-friendly export
- `results/state.json` — cursor/progress
- `results/latest_run.json` — diagnostics for the most recent batch

## Chat control
`wake.txt` exists specifically so a connected ChatGPT/GitHub workflow can update one harmless file and immediately wake the workflow. The task settings remain the source of truth.
