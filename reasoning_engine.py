from pyswip import Prolog
import os

class LegalReasoningEngine:
    def __init__(self):
        try:
            os.environ["SWI_HOME_DIR"] = r"C:\Program Files\swipl"
            self.prolog = Prolog()
            self.prolog.consult("legal_rules.pl")
            print("✅ Prolog loaded successfully")
        except Exception as e:
            print("❌ Error loading Prolog:", e)

    def set_facts(self, age, income, record):
        # Remove old facts
        self.prolog.retractall("age(_)") 
        self.prolog.retractall("income(_)") 
        self.prolog.retractall("criminal_record(_)")

        # Add new facts
        self.prolog.assertz(f"age({age})")
        self.prolog.assertz(f"income({income})")
        self.prolog.assertz(f"criminal_record({record})")

    def evaluate(self):
        explanation = []

        loan = bool(list(self.prolog.query("eligible_for_loan")))
        bail = bool(list(self.prolog.query("eligible_for_bail")))

        # Explanation
        explanation.append("🔍 Reasoning Steps:\n")

        explanation.append("• Checking Loan Eligibility:")
        explanation.append("  - Age ≥ 21")
        explanation.append("  - Income ≥ 25000")
        explanation.append("  - No criminal record")

        if loan:
            explanation.append("  ✔ Loan Approved\n")
        else:
            explanation.append("  ❌ Loan Rejected\n")

        explanation.append("• Checking Bail Eligibility:")
        explanation.append("  - No criminal record")

        if bail:
            explanation.append("  ✔ Bail Granted\n")
        else:
            explanation.append("  ❌ Bail Denied\n")

        return loan, bail, "\n".join(explanation)