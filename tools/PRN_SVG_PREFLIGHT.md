# Generated SVG preflight — AI-035

Version 1.0. Optional offline input gate for **illustrative**, rights-cleared vector graphics entering the existing PRN creative toolkit. It validates a deliberately conservative subset of SVG geometry and inline colours, rejects active elements, references, CSS, external resources, DTD/processing instructions and excessive size/complexity. It returns a SHA256-bound JSON result; no writes, network, model inference, source media change or publishing. Standard Python 3.10+ only, POSIX file descriptor protections. Use an exclusively owned workspace; this is not a renderer sandbox or complete SVG/security validator. A pass is NOT a render, visual fidelity check, rights clearance or publication approval.

```sh
python3 tools/prn_svg_preflight.py --workspace /authorised/creative/workspace --svg /authorised/creative/workspace/illustration.svg --rights-cleared
python3 -m unittest discover -s tests -p test_prn_svg_preflight.py -v
```

Exit 0: geometry-only preflight. Exit 2: rejection; do not pass rejected content to a renderer. It intentionally rejects complex valid SVG (gradients, references, transforms, stylesheets, text and embedded images); do not silently strip them or weaken the gate. Render only the exact accepted hash in an isolated no-network renderer, cap the render dimensions and resources, visually compare output against the approved input, and keep source and version evidence. No generated replacement for genuine venue photos, logo, app captures, products or evidence.

Unlimited-SVG remains an upstream evaluation candidate: official runtime documents x86-64 Linux with compatible NVIDIA GPU (https://github.com/baidu/Unlimited-SVG); no model install or real output claimed. FLUX 3.1 is an API route (https://bfl.ai/models/), not a free local install. Codex Capture is a separate optional plugin (https://help.openai.com/en/articles/20001731-capturing-screenshots-and-videos-in-codex); its genuine demo and privacy QA gates are separate. No new spend, automatic plugin activation or production publishing from this preflight. Disable by not invoking this optional command; existing tools/workflows are unchanged.
