"""
main_tkinter.py  –  LexAI  ·  AI-Based Legal Reasoning System  (Project 4.1)
Full GUI matching terminal output from screenshots.
Runs standalone (built-in Python engine) OR with reasoning_engine.py if present.
"""

import tkinter as tk
from tkinter import font as tkfont
import threading, time

# ══════════════════════════════════════════════════════════════════════════════
#  BUILT-IN INFERENCE ENGINE
# ══════════════════════════════════════════════════════════════════════════════
class InferenceEngine:
    def set_facts(self, name, age, case_type, prior_convictions,
                  employed, permanent_residence, community_ties,
                  flight_risk, outstanding_warrants,
                  witness_intimidation, cooperating):
        self.name                = name
        self.age                 = age
        self.case_type           = case_type
        self.prior_convictions   = prior_convictions
        self.employed            = employed
        self.permanent_residence = permanent_residence
        self.community_ties      = community_ties
        self.flight_risk         = flight_risk
        self.outstanding_warrants= outstanding_warrants
        self.witness_intimidation= witness_intimidation
        self.cooperating         = cooperating

    def _score(self, cp, cf):
        total = cp + cf
        return int(cp / total * 100) if total else 100

    # ── Forward Chaining ───────────────────────────────────────────────────
    def forward_chain(self):
        n  = self.name
        tr = []
        tr.append(("FACT",  f"case_type({n}, {self.case_type})"))
        tr.append(("FACT",  f"prior_convictions({n}, {self.prior_convictions})"))
        tr.append(("FACT",  f"employed({n}) = {self.employed}"))
        tr.append(("FACT",  f"permanent_residence({n}) = {self.permanent_residence}"))
        tr.append(("FACT",  f"community_ties({n}) = {self.community_ties}"))
        tr.append(("FACT",  f"flight_risk_assessed({n}) = {self.flight_risk}"))
        tr.append(("FACT",  f"outstanding_warrants({n}) = {self.outstanding_warrants}"))
        tr.append(("FACT",  f"witness_intimidation({n}) = {self.witness_intimidation}"))

        cp, cf, denial = 0, 0, []

        tr.append(("RULE",  f"bail_denied(X) :- capital_offence(X)"))
        if self.case_type == "capital":
            tr.append(("FAILED", f"capital_offence({n}) → bail_denied fires"))
            denial.append("Capital offence"); cf += 1
        else:
            tr.append(("PROVED", f"~capital_offence({n}) → proceed")); cp += 1

        tr.append(("RULE",  f"bail_denied(X) :- court_flight_risk(X)"))
        if self.flight_risk:
            tr.append(("FAILED", f"court_assessed_flight_risk fires → bail_denied"))
            denial.append("Court-assessed flight risk"); cf += 1
        else:
            tr.append(("PROVED", f"~court_flight_risk({n})")); cp += 1
            tr.append(("RULE",   f"no_flight_risk(X) :- employed(X) ∧ residence(X) ∧ community(X)"))
            if self.employed and self.permanent_residence and self.community_ties:
                tr.append(("PROVED", f"no_flight_risk({n}) ← all sub-goals satisfied"))
            else:
                miss = [x for x, v in [("employed", self.employed),
                                        ("residence", self.permanent_residence),
                                        ("community_ties", self.community_ties)] if not v]
                tr.append(("PROVED", f"partial flight-risk factors: missing {', '.join(miss)}"))

        tr.append(("RULE",  f"bail_denied(X) :- outstanding_warrants(X)"))
        if self.outstanding_warrants:
            tr.append(("FAILED", f"outstanding_warrants({n}) fires → bail_denied"))
            denial.append("Outstanding warrants / FIRs"); cf += 1
        else:
            tr.append(("PROVED", f"~outstanding_warrants({n})")); cp += 1

        tr.append(("RULE",  f"bail_denied(X) :- witness_intimidation_risk(X)"))
        if self.witness_intimidation:
            tr.append(("FAILED", f"witness_intimidation({n}) fires → bail_denied"))
            denial.append("Witness intimidation risk"); cf += 1
        else:
            tr.append(("PROVED", f"~witness_intimidation({n})")); cp += 1

        eligible = len(denial) == 0
        if eligible:
            tr.append(("INFER", f"bail_eligible({n}) ← TRUE — all rules satisfied"))
            if self.prior_convictions > 0:
                tr.append(("INFER", f"enhanced_conditions({n}) ← {self.prior_convictions} > 0 priors < 3"))
            if self.cooperating:
                tr.append(("INFER", f"cooperating({n}) → may reduce bond amount"))
        else:
            for r in denial:
                tr.append(("INFER", f"denial_reason({n}) ← {r}"))

        conds = []
        if eligible:
            if self.prior_convictions > 0: conds.append("Surety bond required")
            conds.append("Periodic check-in with police")
            conds.append("Travel restrictions may apply")
            if self.cooperating: conds.append("Cooperation noted — bond amount may be reduced")
        else:
            conds = denial[:]

        return eligible, tr, self._score(cp, cf), cp, cf, conds

    # ── Backward Chaining ──────────────────────────────────────────────────
    def backward_chain(self):
        n  = self.name
        tr = []
        tr.append(("GOAL",    f"?- bail_eligible({n})"))
        tr.append(("RULE",    f"bail_eligible(X) :- \\+bail_denied(X), no_flight_risk(X)"))

        cp, cf, denial = 0, 0, []
        deny_reasons = []
        if self.case_type == "capital": deny_reasons.append("capital_offence")
        if self.flight_risk:            deny_reasons.append("court_flight_risk")
        if self.outstanding_warrants:   deny_reasons.append("outstanding_warrants")
        if self.witness_intimidation:   deny_reasons.append("witness_intimidation_risk")

        tr.append(("SUBGOAL", f"Trying: \\+bail_denied({n})"))
        if deny_reasons:
            tr.append(("FAILED",  f"bail_denied({n}) proved → bail_eligible fails"))
            for r in deny_reasons:
                denial.append(r.replace("_", " ").title())
            cf += 1
        else:
            tr.append(("PROVED",  f"\\+bail_denied({n}) — no denial rule fired")); cp += 1

        tr.append(("SUBGOAL", f"Trying: no_flight_risk({n})"))
        tr.append(("RULE",    f"no_flight_risk(X) :- employed(X), residence(X), community(X)"))
        nfr = self.employed and self.permanent_residence and self.community_ties
        for lbl, val in [("employed", self.employed),
                         ("permanent_residence", self.permanent_residence),
                         ("community_ties", self.community_ties)]:
            tag = "PROVED" if val else "FAILED"
            tr.append((tag, f"{lbl}({n}) = {val} {'✔' if val else '✘'}"))
        if nfr:
            tr.append(("PROVED",  f"no_flight_risk({n}) ✔")); cp += 1
        else:
            tr.append(("FAILED",  f"no_flight_risk({n}) ✘ — sub-goals not fully satisfied"))
            if not denial: denial.append("No stable flight-risk mitigation")
            cf += 1

        eligible = not deny_reasons and nfr
        tr.append(("INFER", f"bail_eligible({n}) ← {'TRUE (backward proof complete)' if eligible else 'FAILED (backward proof failed)'}"))

        conds = denial if not eligible else ["Backward-chain proof satisfied all sub-goals"]
        return eligible, tr, self._score(cp, cf), cp, cf, conds

    # ── Loan ───────────────────────────────────────────────────────────────
    def evaluate_loan(self, age, income, record):
        n  = self.name
        tr = []
        tr.append(("FACT",  f"age({n}) = {age}"))
        tr.append(("FACT",  f"income({n}) = ₹{income:,}"))
        tr.append(("FACT",  f"criminal_record({n}) = {record}"))
        tr.append(("RULE",  "eligible_for_loan(X) :- age(X)≥21 ∧ income(X)≥25000 ∧ no_record(X)"))
        cp, cf = 0, 0
        if age >= 21:
            tr.append(("PROVED", f"age({n}) = {age} ≥ 21 ✔")); cp += 1
        else:
            tr.append(("FAILED", f"age({n}) = {age} < 21 ✘")); cf += 1
        if income >= 25000:
            tr.append(("PROVED", f"income({n}) = ₹{income:,} ≥ ₹25,000 ✔")); cp += 1
        else:
            tr.append(("FAILED", f"income({n}) = ₹{income:,} < ₹25,000 ✘")); cf += 1
        if record == "no":
            tr.append(("PROVED", f"criminal_record({n}) = no ✔")); cp += 1
        else:
            tr.append(("FAILED", f"criminal_record({n}) = yes ✘")); cf += 1
        eligible = age >= 21 and income >= 25000 and record == "no"
        tr.append(("INFER", f"loan_eligible({n}) ← {'TRUE' if eligible else 'FALSE'}"))
        return eligible, tr, self._score(cp, cf), cp, cf


# ── Try real Prolog engine first ──────────────────────────────────────────────
try:
    from reasoning_engine import LegalReasoningEngine as _Real
    _Real()
    USE_REAL = True
except Exception:
    USE_REAL = False

engine = InferenceEngine()

# ══════════════════════════════════════════════════════════════════════════════
#  COLOUR PALETTE
# ══════════════════════════════════════════════════════════════════════════════
BG      = "#0b0f1a"
PANEL   = "#111827"
PANEL2  = "#0d1420"
BORDER  = "#1c2d45"
GOLD    = "#c9a84c"
GOLD2   = "#e8c87a"
CYAN    = "#22d3ee"
GREEN   = "#10b981"
RED     = "#ef4444"
YELLOW  = "#f59e0b"
PURPLE  = "#a78bfa"
MUTED   = "#4b5e78"
TEXT    = "#e2e8f0"
TEXT_DIM= "#7a8fa6"

# ══════════════════════════════════════════════════════════════════════════════
#  WINDOW
# ══════════════════════════════════════════════════════════════════════════════
root = tk.Tk()
root.title("LexAI  ·  AI-Based Legal Reasoning System  —  Project 4.1")
root.geometry("1120x800")
root.minsize(960, 700)
root.configure(bg=BG)
root.columnconfigure(0, weight=0, minsize=380)
root.columnconfigure(1, weight=1)
root.rowconfigure(1, weight=1)

F_TITLE = tkfont.Font(family="Georgia",      size=17, weight="bold")
F_HEAD  = tkfont.Font(family="Trebuchet MS", size=10, weight="bold")
F_LABEL = tkfont.Font(family="Trebuchet MS", size=10)
F_ENTRY = tkfont.Font(family="Courier New",  size=11)
F_LOG   = tkfont.Font(family="Courier New",  size=10)
F_BADGE = tkfont.Font(family="Georgia",      size=15, weight="bold")
F_BTN   = tkfont.Font(family="Trebuchet MS", size=11, weight="bold")
F_SMALL = tkfont.Font(family="Trebuchet MS", size=9)

# ══════════════════════════════════════════════════════════════════════════════
#  HEADER
# ══════════════════════════════════════════════════════════════════════════════
hdr = tk.Frame(root, bg=PANEL)
hdr.grid(row=0, column=0, columnspan=2, sticky="ew")
hdr.columnconfigure(1, weight=1)
tk.Label(hdr, text="⚖", font=("Segoe UI Emoji", 24), bg=PANEL,
         fg=GOLD).grid(row=0, rowspan=2, column=0, padx=(16, 8), pady=8)
tk.Label(hdr,
         text="AI-BASED LEGAL REASONING SYSTEM  —  Project 4.1",
         font=F_TITLE, bg=PANEL, fg=TEXT,
         anchor="w").grid(row=0, column=1, sticky="w", pady=(8, 0))
tk.Label(hdr,
         text="Forward Chaining  ·  Backward Chaining  ·  Prolog-style Inference Engine",
         font=F_SMALL, bg=PANEL, fg=MUTED,
         anchor="w").grid(row=1, column=1, sticky="w", pady=(0, 8))
tk.Label(hdr,
         text=("● MOCK ENGINE" if not USE_REAL else "● LIVE PROLOG"),
         font=F_SMALL, bg=PANEL,
         fg=YELLOW if not USE_REAL else GREEN
         ).grid(row=0, column=2, padx=16)
tk.Frame(root, bg=GOLD, height=2).grid(row=0, column=0, columnspan=2, sticky="sew")

# ══════════════════════════════════════════════════════════════════════════════
#  LEFT PANEL  —  Input Form
# ══════════════════════════════════════════════════════════════════════════════
left_outer = tk.Frame(root, bg=PANEL)
left_outer.grid(row=1, column=0, sticky="nsew")
left_outer.rowconfigure(0, weight=1)
left_outer.columnconfigure(0, weight=1)

canvas_left = tk.Canvas(left_outer, bg=PANEL, highlightthickness=0)
scroll_left = tk.Scrollbar(left_outer, orient="vertical",
                            command=canvas_left.yview, bg=PANEL,
                            troughcolor=PANEL2)
canvas_left.config(yscrollcommand=scroll_left.set)
canvas_left.grid(row=0, column=0, sticky="nsew")
scroll_left.grid(row=0, column=1, sticky="ns")

left = tk.Frame(canvas_left, bg=PANEL)
left_win = canvas_left.create_window((0, 0), window=left, anchor="nw")

def _left_resize(e):
    canvas_left.itemconfig(left_win, width=e.width)
canvas_left.bind("<Configure>", _left_resize)
left.bind("<Configure>",
          lambda e: canvas_left.config(scrollregion=canvas_left.bbox("all")))

def section_lbl(title):
    f = tk.Frame(left, bg=PANEL)
    f.pack(fill="x", padx=12, pady=(10, 2))
    tk.Frame(f, bg=BORDER, height=1).pack(fill="x")
    tk.Label(f, text=title, font=F_HEAD, bg=PANEL, fg=GOLD,
             anchor="w").pack(fill="x", pady=(4, 0))
    return f

def lentry(parent, label, var, w=14):
    row = tk.Frame(parent, bg=PANEL)
    row.pack(fill="x", padx=6, pady=3)
    tk.Label(row, text=label, font=F_LABEL, bg=PANEL, fg=TEXT_DIM,
             width=28, anchor="w").pack(side="left")
    e = tk.Entry(row, textvariable=var, bg=PANEL2, fg=GOLD2,
                 insertbackground=GOLD, relief="flat",
                 font=F_ENTRY, width=w, bd=4)
    e.pack(side="left")
    return e

def yesno(parent, label, var):
    row = tk.Frame(parent, bg=PANEL)
    row.pack(fill="x", padx=6, pady=3)
    tk.Label(row, text=label, font=F_LABEL, bg=PANEL, fg=TEXT_DIM,
             width=28, anchor="w").pack(side="left")
    for txt, val in (("Yes", True), ("No", False)):
        tk.Radiobutton(row, text=txt, variable=var, value=val,
                       bg=PANEL, fg=TEXT, selectcolor=PANEL2,
                       activebackground=PANEL, activeforeground=GOLD2,
                       font=F_LABEL, relief="flat",
                       cursor="hand2").pack(side="left", padx=6)

# ── Tab switch ────────────────────────────────────────────────────────────────
tab_bar = tk.Frame(left, bg=PANEL)
tab_bar.pack(fill="x", padx=12, pady=(12, 0))
case_mode = tk.StringVar(value="bail")
_tab_btns = {}

def _switch_case(mode):
    case_mode.set(mode)
    for k, b in _tab_btns.items():
        b.config(bg=GOLD if k == mode else PANEL2,
                 fg="#0a0e1a" if k == mode else MUTED)
    bail_body.pack_forget()
    loan_body.pack_forget()
    (bail_body if mode == "bail" else loan_body).pack(fill="x")

for lbl, key in (("BAIL CASE", "bail"), ("LOAN CASE", "loan")):
    b = tk.Button(tab_bar, text=lbl, font=F_BTN, relief="flat",
                  cursor="hand2", bd=0, padx=14, pady=6,
                  command=lambda k=key: _switch_case(k))
    b.pack(side="left", padx=(0, 4))
    _tab_btns[key] = b

# ── Shared – name ─────────────────────────────────────────────────────────────
sec_shared = section_lbl("SUBJECT")
v_name = tk.StringVar()
lentry(sec_shared, "Defendant Name:", v_name, 20)

# ══ BAIL BODY ════════════════════════════════════════════════════════════════
bail_body = tk.Frame(left, bg=PANEL)

sec_case = section_lbl("CASE DETAILS")
sec_case.master = bail_body   # will be re-packed into bail_body below
# Rebuild inside bail_body
for w in sec_case.winfo_children(): w.destroy()
sec_case.pack_forget()

def _bail_sec(title):
    f = tk.Frame(bail_body, bg=PANEL)
    f.pack(fill="x", padx=12, pady=(10, 2))
    tk.Frame(f, bg=BORDER, height=1).pack(fill="x")
    tk.Label(f, text=title, font=F_HEAD, bg=PANEL, fg=GOLD,
             anchor="w").pack(fill="x", pady=(4, 0))
    return f

def _bail_entry(parent, label, var, w=10):
    row = tk.Frame(parent, bg=PANEL)
    row.pack(fill="x", padx=6, pady=3)
    tk.Label(row, text=label, font=F_LABEL, bg=PANEL, fg=TEXT_DIM,
             width=28, anchor="w").pack(side="left")
    e = tk.Entry(row, textvariable=var, bg=PANEL2, fg=GOLD2,
                 insertbackground=GOLD, relief="flat",
                 font=F_ENTRY, width=w, bd=4)
    e.pack(side="left")
    return e

def _bail_yesno(parent, label, var):
    row = tk.Frame(parent, bg=PANEL)
    row.pack(fill="x", padx=6, pady=3)
    tk.Label(row, text=label, font=F_LABEL, bg=PANEL, fg=TEXT_DIM,
             width=28, anchor="w").pack(side="left")
    for txt, val in (("Yes", True), ("No", False)):
        tk.Radiobutton(row, text=txt, variable=var, value=val,
                       bg=PANEL, fg=TEXT, selectcolor=PANEL2,
                       activebackground=PANEL, activeforeground=GOLD2,
                       font=F_LABEL, relief="flat",
                       cursor="hand2").pack(side="left", padx=6)

s1 = _bail_sec("CASE DETAILS")
v_age    = tk.StringVar()
v_priors = tk.StringVar(value="0")
_bail_entry(s1, "Age:", v_age, 8)

v_case_type = tk.StringVar(value="non_violent")
r_ct = tk.Frame(s1, bg=PANEL); r_ct.pack(fill="x", padx=6, pady=3)
tk.Label(r_ct, text="Case Type:", font=F_LABEL, bg=PANEL, fg=TEXT_DIM,
         width=28, anchor="w").pack(side="left")
for lbl2, val2 in (("Non-Violent","non_violent"),("Violent","violent"),("Capital","capital")):
    tk.Radiobutton(r_ct, text=lbl2, variable=v_case_type, value=val2,
                   bg=PANEL, fg=TEXT, selectcolor=PANEL2,
                   activebackground=PANEL, activeforeground=GOLD2,
                   font=F_LABEL, cursor="hand2").pack(side="left", padx=4)

_bail_entry(s1, "Prior Convictions (0-5):", v_priors, 5)

s2 = _bail_sec("PERSONAL CIRCUMSTANCES")
v_employed  = tk.BooleanVar(value=True)
v_residence = tk.BooleanVar(value=True)
v_community = tk.BooleanVar(value=True)
v_cooperate = tk.BooleanVar(value=False)
_bail_yesno(s2, "Stable Employment?",            v_employed)
_bail_yesno(s2, "Permanent Residence?",          v_residence)
_bail_yesno(s2, "Community Ties (family/assets)?", v_community)
_bail_yesno(s2, "Cooperating with Investigation?", v_cooperate)

s3 = _bail_sec("RISK ASSESSMENT")
v_flight   = tk.BooleanVar(value=False)
v_warrants = tk.BooleanVar(value=False)
v_witness  = tk.BooleanVar(value=False)
_bail_yesno(s3, "Flight Risk (Court-assessed)?",  v_flight)
_bail_yesno(s3, "Outstanding Warrants / FIRs?",   v_warrants)
_bail_yesno(s3, "Witness Intimidation Risk?",     v_witness)

s4 = _bail_sec("CHAINING METHOD")
v_chain = tk.StringVar(value="forward")
r_ch = tk.Frame(s4, bg=PANEL); r_ch.pack(fill="x", padx=6, pady=3)
tk.Label(r_ch, text="Method:", font=F_LABEL, bg=PANEL, fg=TEXT_DIM,
         width=28, anchor="w").pack(side="left")
for lbl3, val3 in (("Forward","forward"),("Backward","backward"),("Both","both")):
    tk.Radiobutton(r_ch, text=lbl3, variable=v_chain, value=val3,
                   bg=PANEL, fg=TEXT, selectcolor=PANEL2,
                   activebackground=PANEL, activeforeground=GOLD2,
                   font=F_LABEL, cursor="hand2").pack(side="left", padx=8)

bail_body.pack(fill="x")

# ══ LOAN BODY ════════════════════════════════════════════════════════════════
loan_body = tk.Frame(left, bg=PANEL)

def _loan_sec(title):
    f = tk.Frame(loan_body, bg=PANEL)
    f.pack(fill="x", padx=12, pady=(10, 2))
    tk.Frame(f, bg=BORDER, height=1).pack(fill="x")
    tk.Label(f, text=title, font=F_HEAD, bg=PANEL, fg=GOLD,
             anchor="w").pack(fill="x", pady=(4, 0))
    return f

def _loan_entry(parent, label, var, w=14):
    row = tk.Frame(parent, bg=PANEL)
    row.pack(fill="x", padx=6, pady=3)
    tk.Label(row, text=label, font=F_LABEL, bg=PANEL, fg=TEXT_DIM,
             width=28, anchor="w").pack(side="left")
    e = tk.Entry(row, textvariable=var, bg=PANEL2, fg=GOLD2,
                 insertbackground=GOLD, relief="flat",
                 font=F_ENTRY, width=w, bd=4)
    e.pack(side="left")
    return e

sl = _loan_sec("LOAN DETAILS")
v_loan_age    = tk.StringVar()
v_loan_income = tk.StringVar()
v_loan_record = tk.StringVar(value="no")
_loan_entry(sl, "Age:", v_loan_age, 8)
_loan_entry(sl, "Annual Income (₹):", v_loan_income, 14)
r_rec = tk.Frame(sl, bg=PANEL); r_rec.pack(fill="x", padx=6, pady=3)
tk.Label(r_rec, text="Criminal Record:", font=F_LABEL, bg=PANEL, fg=TEXT_DIM,
         width=28, anchor="w").pack(side="left")
for t, v in (("No","no"),("Yes","yes")):
    tk.Radiobutton(r_rec, text=t, variable=v_loan_record, value=v,
                   bg=PANEL, fg=TEXT, selectcolor=PANEL2,
                   activebackground=PANEL, activeforeground=GOLD2,
                   font=F_LABEL, cursor="hand2").pack(side="left", padx=8)

# ── Eval button (inside left, sticky bottom) ──────────────────────────────────
btn_wrap = tk.Frame(left, bg=PANEL)
btn_wrap.pack(fill="x", padx=12, pady=14, side="bottom")
eval_btn = tk.Button(btn_wrap, text="▶  RUN INFERENCE",
                     font=F_BTN, bg=GOLD, fg="#0a0e1a",
                     relief="flat", cursor="hand2",
                     padx=20, pady=10, bd=0)
eval_btn.pack(fill="x")
eval_btn.bind("<Enter>", lambda e: eval_btn.config(bg=GOLD2))
eval_btn.bind("<Leave>", lambda e: eval_btn.config(bg=GOLD))

# initialise tabs
_switch_case("bail")

# ══════════════════════════════════════════════════════════════════════════════
#  RIGHT PANEL  —  Output
# ══════════════════════════════════════════════════════════════════════════════
right = tk.Frame(root, bg=BG)
right.grid(row=1, column=1, sticky="nsew")
right.rowconfigure(2, weight=1)
right.columnconfigure(0, weight=1)

# ── Verdict bar ───────────────────────────────────────────────────────────────
verdict_bar = tk.Frame(right, bg=PANEL)
verdict_bar.grid(row=0, column=0, sticky="ew", padx=0, pady=(0, 2))
verdict_bar.columnconfigure(1, weight=1)
verdict_icon = tk.Label(verdict_bar, text="—",
                         font=("Segoe UI Emoji", 20), bg=PANEL,
                         fg=MUTED, width=3)
verdict_icon.grid(row=0, column=0, padx=(14, 4), pady=10)
verdict_text = tk.Label(verdict_bar,
                         text="DECISION:  AWAITING INPUT",
                         font=F_BADGE, bg=PANEL, fg=MUTED, anchor="w")
verdict_text.grid(row=0, column=1, sticky="w")
clauses_label = tk.Label(verdict_bar, text="", font=F_SMALL, bg=PANEL,
                          fg=TEXT_DIM)
clauses_label.grid(row=0, column=2, padx=14)

# ── Score bar ─────────────────────────────────────────────────────────────────
score_canvas = tk.Canvas(right, height=24, bg=BG, highlightthickness=0)
score_canvas.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 4))

def _draw_score(score):
    score_canvas.delete("all")
    w = score_canvas.winfo_width() or 700
    bx = 130
    col = GREEN if score > 60 else (YELLOW if score > 30 else RED)
    bar = int((w - bx - 60) * score / 100)
    score_canvas.create_text(6, 12, text="Eligibility Score",
                              font=F_SMALL, fill=TEXT_DIM, anchor="w")
    score_canvas.create_rectangle(bx, 6, w-52, 18, fill=PANEL, outline=BORDER)
    if bar > 0:
        score_canvas.create_rectangle(bx, 6, bx+bar, 18, fill=col, outline="")
    score_canvas.create_text(w-4, 12, text=f"{score}/100",
                              font=F_SMALL, fill=col, anchor="e")

score_canvas.bind("<Configure>", lambda e: _draw_score(0))

# ── Output tab strip ──────────────────────────────────────────────────────────
out_tabs = tk.Frame(right, bg=BG)
out_tabs.grid(row=2, column=0, sticky="nsew")
out_tabs.rowconfigure(1, weight=1)
out_tabs.columnconfigure(0, weight=1)

tab_strip = tk.Frame(out_tabs, bg=BG)
tab_strip.grid(row=0, column=0, sticky="ew")

_out_tab_btns: dict = {}
_active_pane = tk.StringVar(value="trace")

def _switch_out(key):
    _active_pane.set(key)
    for k, b in _out_tab_btns.items():
        b.config(bg=GOLD if k == key else PANEL2,
                 fg="#0a0e1a" if k == key else MUTED)
    trace_pane.grid_remove()
    notes_pane.grid_remove()
    kb_pane.grid_remove()
    {"trace": trace_pane, "notes": notes_pane, "kb": kb_pane}[key].grid()

for lbl4, key4 in (("REASONING TRACE","trace"),
                    ("CONDITIONS / NOTES","notes"),
                    ("KNOWLEDGE BASE","kb")):
    b = tk.Button(tab_strip, text=lbl4, font=F_SMALL, relief="flat",
                  cursor="hand2", bd=0, padx=12, pady=5,
                  command=lambda k=key4: _switch_out(k))
    b.pack(side="left", padx=(0, 2))
    _out_tab_btns[key4] = b

def _text_pane(parent):
    f = tk.Frame(parent, bg=PANEL2)
    f.grid(row=1, column=0, sticky="nsew")
    f.rowconfigure(0, weight=1); f.columnconfigure(0, weight=1)
    t = tk.Text(f, bg=PANEL2, fg=TEXT, font=F_LOG, relief="flat",
                bd=8, wrap="word", state="disabled",
                selectbackground=BORDER, insertbackground=GOLD)
    sb = tk.Scrollbar(f, command=t.yview, bg=PANEL, troughcolor=PANEL2)
    t.config(yscrollcommand=sb.set)
    t.grid(row=0, column=0, sticky="nsew")
    sb.grid(row=0, column=1, sticky="ns")
    return f, t

trace_pane, trace_text = _text_pane(out_tabs)
notes_pane, notes_text = _text_pane(out_tabs)
kb_pane,    kb_text    = _text_pane(out_tabs)

# colour tags
for t in (trace_text, notes_text, kb_text):
    t.tag_config("FACT",    foreground=CYAN)
    t.tag_config("RULE",    foreground=YELLOW)
    t.tag_config("PROVED",  foreground=GREEN)
    t.tag_config("FAILED",  foreground=RED)
    t.tag_config("INFER",   foreground=PURPLE)
    t.tag_config("GOAL",    foreground=GOLD)
    t.tag_config("SUBGOAL", foreground=GOLD2)
    t.tag_config("HEADER",  foreground=GOLD,
                 font=("Trebuchet MS", 10, "bold"))
    t.tag_config("SEP",     foreground=BORDER)
    t.tag_config("score",   foreground=TEXT_DIM)
    t.tag_config("deny",    foreground=RED)
    t.tag_config("green",   foreground=GREEN)
    t.tag_config("comment", foreground=MUTED)
    t.tag_config("kbhead",  foreground=GOLD)
    t.tag_config("kbbody",  foreground=TEXT)

_switch_out("trace")

# ══════════════════════════════════════════════════════════════════════════════
#  KNOWLEDGE BASE (static)
# ══════════════════════════════════════════════════════════════════════════════
def _populate_kb():
    kb_text.config(state="normal")
    kb_text.delete("1.0", "end")
    kb_lines = [
        ("comment", "% ════  KNOWLEDGE BASE  ·  LexAI  Project 4.1  ════\n\n"),
        ("comment", "% Dynamic facts\n"),
        ("kbhead",  ":- dynamic age/1.\n"),
        ("kbhead",  ":- dynamic case_type/2.\n"),
        ("kbhead",  ":- dynamic prior_convictions/2.\n"),
        ("kbhead",  ":- dynamic employed/1.\n"),
        ("kbhead",  ":- dynamic permanent_residence/1.\n"),
        ("kbhead",  ":- dynamic community_ties/1.\n"),
        ("kbhead",  ":- dynamic flight_risk_assessed/1.\n"),
        ("kbhead",  ":- dynamic outstanding_warrants/1.\n"),
        ("kbhead",  ":- dynamic witness_intimidation/1.\n\n"),
        ("comment", "% ── Bail Rules ──────────────────────────────\n"),
        ("kbhead",  "bail_denied(X) :- "), ("kbbody", "capital_offence(X).\n"),
        ("kbhead",  "bail_denied(X) :- "), ("kbbody", "court_flight_risk(X).\n"),
        ("kbhead",  "bail_denied(X) :- "), ("kbbody", "outstanding_warrants(X).\n"),
        ("kbhead",  "bail_denied(X) :- "), ("kbbody", "witness_intimidation_risk(X).\n\n"),
        ("kbhead",  "no_flight_risk(X) :- "),
        ("kbbody",  "employed(X), residence(X), community(X).\n\n"),
        ("kbhead",  "bail_eligible(X) :- "),
        ("kbbody",  "\\+bail_denied(X), no_flight_risk(X).\n\n"),
        ("comment", "% ── Loan Rules ──────────────────────────────\n"),
        ("kbhead",  "eligible_for_loan(X) :- "),
        ("kbbody",  "age(X,A), A>=21,\n  income(X,I), I>=25000,\n  criminal_record(X,no).\n"),
    ]
    for tag, txt in kb_lines:
        kb_text.insert("end", txt, tag)
    kb_text.config(state="disabled")

_populate_kb()

# ══════════════════════════════════════════════════════════════════════════════
#  WRITE HELPERS
# ══════════════════════════════════════════════════════════════════════════════
def _write(widget, lines):
    widget.config(state="normal")
    widget.delete("1.0", "end")
    for tag, txt in lines:
        widget.insert("end", txt, tag)
    widget.config(state="disabled")
    widget.see("1.0")

def _build_trace(name, method, trace, cp, cf):
    SEP = "─" * 62 + "\n"
    out = []
    out.append(("HEADER", f"  BAIL ELIGIBILITY — {name}  [{method}]\n"))
    out.append(("SEP",    SEP))
    out.append(("HEADER", "▶  Reasoning Trace\n\n"))
    tag_map = {"FACT":"FACT","RULE":"RULE","PROVED":"PROVED",
               "FAILED":"FAILED","INFER":"INFER",
               "GOAL":"GOAL","SUBGOAL":"SUBGOAL"}
    prefix  = {"FACT":"[FACT]   ","RULE":"[RULE]   ",
               "PROVED":"[✔ PROVED]  ","FAILED":"[✘ FAILED]  ",
               "INFER":"[INFER]  ","GOAL":"[GOAL]   ","SUBGOAL":"[SUBGOAL]"}
    for tag, txt in trace:
        t = tag_map.get(tag, "score")
        p = prefix.get(tag, "         ")
        out.append((t, f"  {p}{txt}\n"))
    out.append(("SEP",   "\n" + SEP))
    out.append(("score", f"  Clauses proved: {cp}  |  Clauses failed: {cf}\n"))
    return out

def _build_loan_trace(name, trace, cp, cf):
    SEP = "─" * 62 + "\n"
    out = []
    out.append(("HEADER", f"  LOAN ELIGIBILITY — {name}  [FORWARD CHAINING]\n"))
    out.append(("SEP",    SEP))
    out.append(("HEADER", "▶  Reasoning Trace\n\n"))
    tag_map = {"FACT":"FACT","RULE":"RULE","PROVED":"PROVED",
               "FAILED":"FAILED","INFER":"INFER"}
    prefix  = {"FACT":"[FACT]   ","RULE":"[RULE]   ",
               "PROVED":"[✔ PROVED]  ","FAILED":"[✘ FAILED]  ",
               "INFER":"[INFER]  "}
    for tag, txt in trace:
        t = tag_map.get(tag, "score")
        p = prefix.get(tag, "         ")
        out.append((t, f"  {p}{txt}\n"))
    out.append(("SEP",   "\n" + SEP))
    out.append(("score", f"  Clauses proved: {cp}  |  Clauses failed: {cf}\n"))
    return out

def _write_notes(conditions, eligible):
    lines = []
    if eligible:
        lines.append(("HEADER", "● Conditions / Notes\n"))
        for c in conditions:
            lines.append(("green", f"  • {c}\n"))
    else:
        lines.append(("HEADER", "● Reasons for Denial\n"))
        for c in conditions:
            lines.append(("deny", f"  • {c}\n"))
    _write(notes_text, lines)

# ══════════════════════════════════════════════════════════════════════════════
#  EVALUATE
# ══════════════════════════════════════════════════════════════════════════════
def evaluate():
    name = v_name.get().strip() or "Defendant"
    mode = case_mode.get()
    eval_btn.config(bg=MUTED, text="⏳  PROCESSING…", state="disabled")

    def _work():
        time.sleep(0.35)
        if mode == "bail":
            try:
                age    = int(v_age.get().strip())
                priors = int(v_priors.get().strip())
            except ValueError:
                root.after(0, lambda: _err("Age and Prior Convictions must be whole numbers."))
                return

            engine.set_facts(name, age,
                             v_case_type.get(), priors,
                             v_employed.get(), v_residence.get(),
                             v_community.get(), v_flight.get(),
                             v_warrants.get(), v_witness.get(),
                             v_cooperate.get())

            chain   = v_chain.get()
            all_out = []
            eligible = False; score = 0; cp = 0; cf = 0; conds = []

            if chain in ("forward", "both"):
                eligible, tr, score, cp, cf, conds = engine.forward_chain()
                all_out += _build_trace(name, "FORWARD CHAINING", tr, cp, cf)

            if chain in ("backward", "both"):
                e2, tr2, s2, cp2, cf2, c2 = engine.backward_chain()
                if chain == "both":
                    all_out.append(("SEP", "\n" + "═"*62 + "\n\n"))
                all_out += _build_trace(name, "BACKWARD CHAINING", tr2, cp2, cf2)
                if chain == "backward":
                    eligible = e2; score = s2; cp = cp2; cf = cf2; conds = c2

            def _upd():
                _write(trace_text, all_out)
                _write_notes(conds, eligible)
                _draw_score(score)
                clauses_label.config(text=f"proved: {cp}  failed: {cf}")
                if eligible:
                    verdict_icon.config(text="✔", fg=GREEN)
                    verdict_text.config(text=f"DECISION:  BAIL GRANTED  —  {name}", fg=GREEN)
                    verdict_bar.config(bg="#0d1f0d")
                else:
                    verdict_icon.config(text="✘", fg=RED)
                    verdict_text.config(text=f"DECISION:  BAIL DENIED  —  {name}", fg=RED)
                    verdict_bar.config(bg="#1f0d0d")
                eval_btn.config(bg=GOLD, text="▶  RUN INFERENCE", state="normal")
                _switch_out("trace")
            root.after(0, _upd)

        else:  # loan
            try:
                age    = int(v_loan_age.get().strip())
                income = int(v_loan_income.get().strip())
            except ValueError:
                root.after(0, lambda: _err("Age and Income must be whole numbers."))
                return
            record = v_loan_record.get()
            engine.name = name
            eligible, tr, score, cp, cf = engine.evaluate_loan(age, income, record)
            out = _build_loan_trace(name, tr, cp, cf)
            conds = (["Loan disbursement within 7 working days",
                      "Monthly repayment schedule applicable",
                      "Documentation required: ID, income proof"]
                     if eligible else
                     ["Does not meet minimum eligibility criteria"])

            def _upd_loan():
                _write(trace_text, out)
                _write_notes(conds, eligible)
                _draw_score(score)
                clauses_label.config(text=f"proved: {cp}  failed: {cf}")
                if eligible:
                    verdict_icon.config(text="✔", fg=GREEN)
                    verdict_text.config(text=f"DECISION:  LOAN APPROVED  —  {name}", fg=GREEN)
                    verdict_bar.config(bg="#0d1f0d")
                else:
                    verdict_icon.config(text="✘", fg=RED)
                    verdict_text.config(text=f"DECISION:  LOAN REJECTED  —  {name}", fg=RED)
                    verdict_bar.config(bg="#1f0d0d")
                eval_btn.config(bg=GOLD, text="▶  RUN INFERENCE", state="normal")
                _switch_out("trace")
            root.after(0, _upd_loan)

    threading.Thread(target=_work, daemon=True).start()

def _err(msg):
    eval_btn.config(bg=GOLD, text="▶  RUN INFERENCE", state="normal")
    _write(trace_text, [("FAILED", f"\n  ⚠  {msg}\n")])

eval_btn.config(command=evaluate)
root.bind("<Return>", lambda e: evaluate())

# ── placeholder ───────────────────────────────────────────────────────────────
_write(trace_text, [
    ("HEADER", "  LexAI  ·  AI-Based Legal Reasoning System  —  Project 4.1\n"),
    ("SEP",    "─" * 62 + "\n\n"),
    ("FACT",   "  Fill in the form on the left and click RUN INFERENCE.\n\n"),
    ("INFER",  "  Bail Case:  Forward / Backward / Both chaining modes\n"),
    ("RULE",   "  Bail Rules: capital offence · flight risk · warrants · witness\n"),
    ("INFER",  "  Loan Case:  Age ≥ 21 · Income ≥ ₹25,000 · No record\n\n"),
    ("score",  "  Keyboard shortcut: Enter\n"),
])

# ══════════════════════════════════════════════════════════════════════════════
root.mainloop()