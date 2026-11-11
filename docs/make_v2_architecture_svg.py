#!/usr/bin/env python3
"""Write figures/fig_g_architecture_workflow.svg (pure Python, no dependencies)."""
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parents[1] / "figures" / "fig_g_architecture_workflow.svg"
parts = []


def box(x, y, w, h, title, lines, fill="#eef4fb", stroke="#2b5d9b"):
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
    parts.append(f'<text x="{x + w / 2}" y="{y + 22}" text-anchor="middle" font-weight="bold" font-size="13">{escape(title)}</text>')
    for i, t in enumerate(lines):
        parts.append(f'<text x="{x + w / 2}" y="{y + 42 + i * 16}" text-anchor="middle" font-size="11">{escape(t)}</text>')


def arrow(points, dash=False):
    d = " ".join(f"{px},{py}" for px, py in points)
    parts.append(f'<polyline points="{d}" fill="none" stroke="#333" stroke-width="1.8" marker-end="url(#a)"' + (' stroke-dasharray="5,4"' if dash else "") + "/>")


def zone(x, y, w, h, label, fill, stroke):
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="2" stroke-dasharray="8,5"/>')
    parts.append(f'<text x="{x + 14}" y="{y + 22}" font-size="13" font-weight="bold" fill="{stroke}">{escape(label)}</text>')


W, H = 1280, 740
zone(20, 50, 1240, 190, "Trusted client: feature extraction and encryption (holds the CKKS secret key)", "#f6fbf3", "#3b8a2e")
xs = [50, 290, 530, 770, 1010]
top = [("1. Bacterial FASTA", ["assembly, 0.5-13 Mb", "A/C/G/T runs used"]),
       ("2. 64 windows", ["evenly spaced, ~2,000 bases", "max 512 tokens each"]),
       ("3. DNABERT-S + LoRA", ["encoder 117,068,544 params", "frozen + 1,327,104 adapter", "(merged; fp32 inference)"]),
       ("4. 768-d vector", ["masked token mean per", "window, mean over windows"]),
       ("5. CKKS encrypt", ["TenSEAL; vector encrypted", "with the client key"])]
for x, (t, l) in zip(xs, top):
    box(x, 100, 190, 110, t, l)
for a, b in zip(xs, xs[1:]):
    arrow([(a + 190, 155), (b, 155)])
zone(380, 270, 560, 150, "Separate server process (no secret key)", "#fdf5ee", "#b5651d")
box(410, 308, 500, 90, "6. CKKS 21-head scoring", ["1 primary linear head (768 weights + bias) + 20 bootstrap heads", "encrypted dot products -> 21 encrypted logits", "max |logit error| 1.09e-05 on 200 holdout genomes"], "#fff", "#b5651d")
arrow([(1105, 210), (1105, 353), (910, 353)])
zone(20, 450, 1240, 250, "Trusted client: decrypt, assess, report", "#f6fbf3", "#3b8a2e")
arrow([(380, 353), (145, 353), (145, 500)])
xs2 = [45, 245, 445, 645, 845, 1045]
bottom = [("7. Decrypt + calibrate", ["temperature scaling", "operating threshold 0.35"]),
          ("8. Uncertainty", ["20-head bootstrap", "disagreement (head-only)"]),
          ("9. Familiarity", ["FracMinHash containment", "to 5,600 training genomes", "4 bands"]),
          ("10. Verdict + tier", ["LIKELY / UNLIKELY / UNCERTAIN", "tier HIGH/MEDIUM/LOW", "(exploratory 15% cap)"]),
          ("11. Evidence + PDA", ["optional GFF3 / AMRFinder", "mechanism-aware PDA", "separate channel"]),
          ("12. Report", ["strict JSON + Markdown", "requires_review = true", "not a diagnosis"])]
for x, (t, l) in zip(xs2, bottom):
    box(x, 500, 170, 110, t, l)
for a, b in zip(xs2, xs2[1:]):
    arrow([(a + 170, 555), (b, 555)])
parts.append('<text x="640" y="640" text-anchor="middle" font-size="12" fill="#444">Deployed encoder: v2 tuned (LoRA variant A, seed 1, epoch 2). Sealed holdout decision: NOT_PROMOTED_V1_REMAINS_ACTIVE (specificity gate failed).</text>')
parts.append('<text x="640" y="662" text-anchor="middle" font-size="12" fill="#444">CKKS covers the linear head only; the encoder, calibration and PDA run on the client. Research prototype, not a clinical tool.</text>')
parts.append('<text x="640" y="684" text-anchor="middle" font-size="12" fill="#444">Calibrator is applied after decryption on the client.</text>')
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI, Arial, sans-serif">'
       '<defs><marker id="a" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8 z" fill="#333"/></marker></defs>'
       f'<rect width="{W}" height="{H}" fill="#fff"/>'
       '<text x="640" y="30" text-anchor="middle" font-size="18" font-weight="bold">HelixGuard v2 analysis workflow</text>'
       + "".join(parts) + "</svg>")
OUT.write_text(svg, encoding="utf-8")
print("wrote", OUT)
