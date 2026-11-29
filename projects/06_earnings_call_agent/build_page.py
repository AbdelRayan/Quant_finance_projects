"""Fill page_template.html with the sample transcript and reference output.

    python projects/06_earnings_call_agent/build_page.py [out.html]
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "earnings_call_signal_anatomy.html"
html = (HERE / "page_template.html").read_text()
html = html.replace("__TRANSCRIPT__", (HERE / "sample_transcript.json").read_text().strip())
html = html.replace("__OUTPUT__", (HERE / "reference_output.json").read_text().strip())
out.write_text(html)
print("wrote", out)
