"""
BankAssist RAG — Summary Evaluation Golden Dataset
====================================================
Sample conversation histories paired with reference summaries for validating
the SummaryEvaluator metrics.

Each entry contains:
  - `conversation_history`: List of user/assistant turn dicts.
  - `reference_summary`: The expected structured markdown summary.
  - `description`: Human-readable label for the test case.

These are used by both the unit tests and manual evaluation scripts.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# Golden Summary Test Dataset
# ---------------------------------------------------------------------------
SUMMARY_GOLDEN_DATASET: list[dict] = [
    # -----------------------------------------------------------------------
    # 1. Simple single-question KYC session
    # -----------------------------------------------------------------------
    {
        "description": "Single-question KYC inquiry",
        "conversation_history": [
            {
                "role": "user",
                "content": "What documents are required for KYC verification?",
            },
            {
                "role": "assistant",
                "content": (
                    "For KYC verification, you need to submit the following documents: "
                    "1. Identity Proof: Aadhaar Card, PAN Card, Voter ID, or Passport. "
                    "2. Address Proof: Aadhaar Card, Utility Bill (not older than 3 months), "
                    "or Ration Card. 3. Recent passport-size photograph. "
                    "You can also complete e-KYC online using your Aadhaar number and OTP."
                ),
            },
        ],
        "reference_summary": (
            "- **Summary Paragraph**: The customer inquired about the documents "
            "required for KYC verification. The assistant provided a detailed list "
            "including identity proof (Aadhaar, PAN, Voter ID, Passport), address "
            "proof (Aadhaar, Utility Bill, Ration Card), and a passport-size photograph. "
            "The option of completing e-KYC online using Aadhaar and OTP was also mentioned.\n"
            "- **Topics Discussed**: KYC Requirements & Online Process\n"
            "- **Products Mentioned**: KYC Verification, Digital e-KYC, Aadhaar Card, PAN Card\n"
            "- **Key Inquiries**: (1) What documents are required for KYC verification?\n"
            "- **Resolutions Provided**: (1) Listed required identity and address proof "
            "documents; (2) Mentioned e-KYC online option via Aadhaar OTP\n"
            "- **Pending/Action Items**: None"
        ),
    },
    # -----------------------------------------------------------------------
    # 2. Multi-turn savings account inquiry
    # -----------------------------------------------------------------------
    {
        "description": "Multi-turn savings account inquiry",
        "conversation_history": [
            {
                "role": "user",
                "content": "What is the minimum balance for a savings account?",
            },
            {
                "role": "assistant",
                "content": (
                    "The minimum balance for a Savings Account depends on the branch "
                    "location: ₹1,000 for Metro branches, ₹500 for Urban branches, "
                    "and ₹250 for Rural/Semi-Urban branches."
                ),
            },
            {
                "role": "user",
                "content": "What is the interest rate on savings account?",
            },
            {
                "role": "assistant",
                "content": (
                    "The current interest rate on Savings Account is 2.70% per annum "
                    "for balances up to ₹10 lakh, and 3.00% per annum for balances "
                    "above ₹10 lakh."
                ),
            },
            {
                "role": "user",
                "content": "Can I open the account online?",
            },
            {
                "role": "assistant",
                "content": (
                    "Yes, you can open a Savings Account online through our website "
                    "or mobile banking app. You will need your Aadhaar number for "
                    "e-KYC verification. The process takes approximately 15 minutes."
                ),
            },
        ],
        "reference_summary": (
            "- **Summary Paragraph**: The customer asked about savings account "
            "minimum balance requirements, interest rates, and online account "
            "opening. The assistant explained location-based minimum balances "
            "(₹1,000 Metro, ₹500 Urban, ₹250 Rural), interest rates (2.70% up "
            "to ₹10 lakh, 3.00% above), and confirmed online account opening "
            "is available via the website or mobile app with Aadhaar e-KYC.\n"
            "- **Topics Discussed**: Account Eligibility, Interest Rates, "
            "KYC Requirements & Online Process\n"
            "- **Products Mentioned**: Savings Account, Digital e-KYC, "
            "Mobile Banking / App, Aadhaar Card\n"
            "- **Key Inquiries**: (1) What is the minimum balance for a savings "
            "account?; (2) What is the interest rate on savings account?; "
            "(3) Can I open the account online?\n"
            "- **Resolutions Provided**: (1) Provided location-based minimum "
            "balance requirements; (2) Quoted current interest rates by balance "
            "tier; (3) Confirmed online opening via website/app with e-KYC\n"
            "- **Pending/Action Items**: None"
        ),
    },
    # -----------------------------------------------------------------------
    # 3. Home loan product session
    # -----------------------------------------------------------------------
    {
        "description": "Home loan inquiry with document requirements",
        "conversation_history": [
            {
                "role": "user",
                "content": "I want to apply for a home loan. What is the eligibility?",
            },
            {
                "role": "assistant",
                "content": (
                    "To be eligible for a Home Loan, you must be a salaried or "
                    "self-employed individual aged 21-60 years. Minimum monthly "
                    "income should be ₹25,000. The loan amount depends on your "
                    "repayment capacity and property value."
                ),
            },
            {
                "role": "user",
                "content": "What documents do I need to submit?",
            },
            {
                "role": "assistant",
                "content": (
                    "For a Home Loan application, you need: completed application "
                    "form, passport-size photographs, identity proof (Aadhaar/PAN/"
                    "Passport), address proof, latest 3 months salary slips, "
                    "Form 16, bank statements for 6 months, and property documents "
                    "including sale deed, NOC, and approved building plan."
                ),
            },
        ],
        "reference_summary": (
            "- **Summary Paragraph**: The customer inquired about home loan "
            "eligibility and required documents. The assistant explained that "
            "applicants must be aged 21-60, salaried or self-employed, with a "
            "minimum income of ₹25,000 per month. Required documents include "
            "identity/address proof, salary slips, Form 16, bank statements, "
            "and property documents.\n"
            "- **Topics Discussed**: Account Eligibility, Document Submission "
            "& Verification\n"
            "- **Products Mentioned**: Home Loan, Aadhaar Card, PAN Card\n"
            "- **Key Inquiries**: (1) What is the eligibility for a home loan?; "
            "(2) What documents are needed to submit?\n"
            "- **Resolutions Provided**: (1) Provided age, income, and employment "
            "eligibility criteria; (2) Listed all required documents including "
            "identity proof, salary slips, and property documents\n"
            "- **Pending/Action Items**: None"
        ),
    },
    # -----------------------------------------------------------------------
    # 4. Grievance escalation workflow
    # -----------------------------------------------------------------------
    {
        "description": "Complaint escalation multi-step workflow",
        "conversation_history": [
            {
                "role": "user",
                "content": (
                    "I filed a complaint at my branch 2 weeks ago but nobody "
                    "has responded. How can I escalate this?"
                ),
            },
            {
                "role": "assistant",
                "content": (
                    "I understand your concern. If your complaint has not been "
                    "resolved at the branch level, you can escalate it through "
                    "the following channels: 1. Contact the Regional Manager of "
                    "your zone. 2. If unresolved, escalate to the Zonal Manager. "
                    "3. Write to the Chief Grievance Redressal Officer at Head "
                    "Office. 4. If still unresolved within 30 days, you can "
                    "approach the Banking Ombudsman."
                ),
            },
            {
                "role": "user",
                "content": "How do I contact the Banking Ombudsman?",
            },
            {
                "role": "assistant",
                "content": (
                    "You can file a complaint with the Banking Ombudsman online "
                    "at the RBI's CMS portal (https://cms.rbi.org.in), by email "
                    "to the regional Ombudsman office, or by sending a written "
                    "complaint by post. The complaint must be filed within one "
                    "year of the bank's final response."
                ),
            },
        ],
        "reference_summary": (
            "- **Summary Paragraph**: The customer reported an unresolved "
            "complaint filed at a branch two weeks ago and asked about "
            "escalation options. The assistant outlined the escalation "
            "hierarchy: Regional Manager, Zonal Manager, Chief Grievance "
            "Redressal Officer, and finally the Banking Ombudsman. The "
            "customer then asked how to contact the Ombudsman, and the "
            "assistant provided online, email, and postal filing options.\n"
            "- **Topics Discussed**: Grievance Escalation, Branch Visit Guidelines\n"
            "- **Products Mentioned**: General Banking Services\n"
            "- **Key Inquiries**: (1) How to escalate an unresolved branch "
            "complaint?; (2) How to contact the Banking Ombudsman?\n"
            "- **Resolutions Provided**: (1) Provided 4-step escalation "
            "hierarchy; (2) Listed Ombudsman contact methods (online portal, "
            "email, post) with filing deadline\n"
            "- **Pending/Action Items**: Customer needs to follow up with "
            "Regional Manager or file Ombudsman complaint"
        ),
    },
    # -----------------------------------------------------------------------
    # 5. Mixed-topic session (credit card + net banking)
    # -----------------------------------------------------------------------
    {
        "description": "Mixed topics: credit card and net banking",
        "conversation_history": [
            {
                "role": "user",
                "content": "What are the annual fees for your credit card?",
            },
            {
                "role": "assistant",
                "content": (
                    "Our credit card annual fees vary by card type: Classic Card "
                    "has ₹500 annual fee (waived on spending ₹50,000/year), Gold "
                    "Card has ₹1,500 annual fee, and Platinum Card has ₹3,000 "
                    "annual fee with complimentary lounge access."
                ),
            },
            {
                "role": "user",
                "content": "Also, how do I activate net banking?",
            },
            {
                "role": "assistant",
                "content": (
                    "To activate Net Banking, visit our website and click on "
                    "'New User Registration'. Enter your account number, debit "
                    "card details, and registered mobile number to receive an "
                    "OTP. After verification, set your login and transaction "
                    "passwords. You can also visit your home branch with a "
                    "physical application form."
                ),
            },
        ],
        "reference_summary": (
            "- **Summary Paragraph**: The customer asked about credit card "
            "annual fees and net banking activation. The assistant detailed "
            "fees for Classic (₹500), Gold (₹1,500), and Platinum (₹3,000) "
            "cards, and explained the online net banking registration process "
            "using account number, debit card, and mobile OTP.\n"
            "- **Topics Discussed**: Fees & Charges, Service Timelines\n"
            "- **Products Mentioned**: Credit Card, Debit Card, Net Banking\n"
            "- **Key Inquiries**: (1) What are the annual fees for the credit "
            "card?; (2) How to activate net banking?\n"
            "- **Resolutions Provided**: (1) Listed annual fees by card tier "
            "with waiver conditions; (2) Explained online and branch-based "
            "net banking activation steps\n"
            "- **Pending/Action Items**: None"
        ),
    },
]


def get_summary_evaluation_dataset() -> list[dict]:
    """Return the golden summary test dataset."""
    return SUMMARY_GOLDEN_DATASET
