"""GST refund tool - Statement 1A (offline utility v3.0, GST_REFUND_S01A).

Reads GSTR-2B, GSTR-1 and the Tally purchase / sales registers, builds the Statement 1A lines
(one line per document + HSN + rate + category), runs the utility's own checks and writes the
upload JSON in the layout the utility's macro writes (version 3.0).

Nothing here guesses silently: every line the tool could not fill from a file, and every default it
applied, is listed for review. The JSON is written only when no line breaks a utility rule.

Stages (one module each):
  sources/   read the files (gstr2b, gstr1, tally) and tell them apart (detect)
  inward     2B bill -> match to purchase register -> cross-check -> split -> fill (A-U)
  outward    GSTR-1 document -> sales register HSN -> rows (V-AF)
  rules      category, 17(5) hints, eligibility, what is remembered per client
  review     what is not entered, held for the CA
  checks     the utility's own validation rules
  export     portal JSON and the review Excel
  pipeline   the whole run, and the re-check of an edited Excel
"""
from .common import *          # noqa: F401,F403  (lists, types and helpers, e.g. DOC, T_REG, in_line)
from .common import _d         # noqa: F401
from .sources.tally import read_register, is_register        # noqa: F401
from .sources.detect import detect                           # noqa: F401
from .inward import build_inward                             # noqa: F401
from .outward import build_outward                           # noqa: F401
from .rules import apply_eligibility, category_of, learn     # noqa: F401
from .checks import check_header, check_in, check_out, cross_checks, finalize   # noqa: F401
from .export import to_json, to_excel                        # noqa: F401
from .pipeline import run, rerun                             # noqa: F401
