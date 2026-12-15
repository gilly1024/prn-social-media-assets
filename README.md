# PRN Social Media Assets — CANONICAL AUTHORITY

> ## BEFORE PERFORMING ANY PRN SOCIAL-MEDIA WORK: READ THIS REPOSITORY FIRST.

This repository is the **single canonical authority** for all Paranormal Response Network (PRN)
social-media operations, brand voice and approved media assets. It is also the **permanent asset
handoff location** used by AI agents (ChatGPT, Claude) and Postiz.

It also contains the canonical pointer and format-lock instructions for Greg's approved PRN report
families. The exact venue-specific master-reference PDFs themselves remain in the connected private
Google Drive rather than this public repository.

Historical social-media or brand-voice material found anywhere else — including in
`gilly1024/prn-brain` — is **NOT authoritative** unless it is explicitly referenced from this
repository.

---

## Canonical documents

| File | What it controls |
| --- | --- |
| [`BRAND_VOICE.md`](BRAND_VOICE.md) | PRN social brand voice and tone |
| [`SOCIAL_CONTENT_ENGINE.md`](SOCIAL_CONTENT_ENGINE.md) | How PRN social content is selected, structured and created |
| [`VIDEO_STYLE_GUIDE.md`](VIDEO_STYLE_GUIDE.md) | Video production style and standards |
| [`CREATIVE_PRODUCTION.md`](CREATIVE_PRODUCTION.md) | Mandatory creative-production entry point, benchmark standards, agent tool selection and continuous improvement |
| [`VIDEO_EXPORT_AND_PLAYBACK_LOCK.md`](VIDEO_EXPORT_AND_PLAYBACK_LOCK.md) | Mandatory in-chat MP4 compatibility, playback QA, audio and animated-closeout rules |
| [`SOCIAL_PROMPT_LIBRARY.md`](SOCIAL_PROMPT_LIBRARY.md) | Reusable prompts, templates and build instructions |
| [`PUBLISHING_WORKFLOW.md`](PUBLISHING_WORKFLOW.md) | Approval, GitHub asset upload, Postiz ingestion, duplicate checking and publishing |
| [`REPORTS/00_READ_FIRST_REPORT_FORMATS.md`](REPORTS/00_READ_FIRST_REPORT_FORMATS.md) | Owner-approved historical-background and post-investigation report format locks; exact master PDFs are in private Drive |

## Asset locations

| Directory | Contents |
| --- | --- |
| [`assets/images/`](assets/images/) | Approved and reusable image assets |
| [`assets/videos/`](assets/videos/) | Approved and reusable video assets |
| [`REPORTS/`](REPORTS/) | Instructions and source-of-truth pointers for approved PRN report formats; no venue-specific master PDFs are stored publicly here |

---

## Operating rules — non-negotiable

- **Greg's explicit approval and instruction control publication.**
- **Creating content is not permission to publish it.**
- **Generating media is not permission to publish it.**
- **Uploading media to this repository is not permission to publish it.**
- Before making or editing any PRN visual, animation, advert, soundtrack or video, read
  [`CREATIVE_PRODUCTION.md`](CREATIVE_PRODUCTION.md) and load the current private production toolkit/skill where accessible.
- For every PRN social-video task, agents must read and obey
  [`VIDEO_EXPORT_AND_PLAYBACK_LOCK.md`](VIDEO_EXPORT_AND_PLAYBACK_LOCK.md) before delivery.
- Agents **upload approved assets automatically**. Greg is **not** the media-transfer layer —
  he must never be asked to download, drag, re-upload or hand-carry files between services.
- Public GitHub **raw URLs** are the ingestion mechanism for Postiz.
- Postiz must be **verified to hold the real media asset** before any publication.
- **Duplicate checks are mandatory** immediately before publication.
- Failed or uncertain publication attempts must **not** be blindly retried — inspect the
  destination state first.
- **No secrets, tokens, API keys or passwords belong in this repository.** It is public.

### Mandatory Facebook and TikTok caption rule

Unless Greg explicitly overrides it for a particular post, every new Facebook and TikTok caption
must contain both of these elements:

- The standalone CTA `Link in bio.`
- The hashtag `#FYP`

Each must appear **exactly once**. Check case-insensitively before adding them so neither is
duplicated. Facebook captions must also retain the exact clickable PRN destination URL; `Link in
bio.` is an additional CTA, not a replacement for that URL. This rule does not automatically apply
to Instagram, YouTube, Bluesky or LinkedIn.

---

## Media handoff — how an agent publishes an asset

Approved media is committed to `assets/videos/` or `assets/images/`, then served from:

```
https://raw.githubusercontent.com/gilly1024/prn-social-media-assets/main/<path>
```

This URL requires **no authentication** and is fetchable by Postiz directly.

**Verified working** — see `assets/videos/claude-upload-proof.mp4`, uploaded by an AI agent via the
authenticated GitHub Contents API and fetched back unauthenticated as byte-identical MP4 bytes.

**Known characteristic:** `raw.githubusercontent.com` serves all files with
`Content-Type: application/octet-stream`, never `video/mp4`. This is GitHub's deliberate
anti-XSS behaviour. The bytes are correct and the file is a valid MP4; any consumer that
insists on a `video/*` content-type header must sniff the file body instead. Confirm Postiz
has accepted the real asset before publishing.

## Optional illustrated motion proof v1.0 (AI-035 and AI-036)

In a disposable, resource-limited, network-disabled POSIX environment with Python 3.11+,
Inkscape, FFmpeg (libx264 and AAC) and FFprobe, use a private, exclusively owned local
folder supporting hard links. Use only trusted, rights-cleared illustrations with explicit
9:16 width and height matching the [geometry rules](tools/PRN_SVG_PREFLIGHT.md).
The two flags are declarations. The command does not create a sandbox or grant rights.

```sh
python3 tools/illustration_review.py --workspace /private/proof --svg /private/proof/art.svg --rights-cleared --isolated-offline
PYTHONPATH=tools python3 -B -m unittest discover -s tests -p 'test_illustration_review.py' -v
```

The existing 1.6.1 preflight checks the bytes sent to Inkscape. The command adds a
gentle push-in over black and runs the existing playback checker before placing
`illustration-review.mp4` in the folder without overwriting. Keep the printed JSON
with the source, render and clip hashes. The internal proof is three seconds long,
720×1280, 90 frames with silent stereo AAC (low bitrate advisory expected).
Compare the actual artwork, framing and motion manually. No model, provider fee,
upload, publication or automatic invocation. Skip the command to disable it.
This does not qualify Unlimited-SVG or FLUX, prove authentic app capture or
replace a final creative, rights, privacy or audio review. Never substitute an
illustration for real evidence, a venue, product, official logo or app screen.
