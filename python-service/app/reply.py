"""Reply builder (mirrors node-service/core/reply.js). agent_summary and
recommended_next_action are internal-facing (English); customer_reply is localized."""

NUDGE_EN = "Please never share your PIN or OTP with anyone."
NUDGE_BN = "অনুগ্রহ করে আপনার পিন বা ওটিপি কারো সাথে শেয়ার করবেন না।"


def _ref(txn_id):
    return " (transaction %s)" % txn_id if txn_id else ""


def build(case_type, evidence, classification, lang):
    txn_id = evidence["relevantTransactionId"]
    r = _ref(txn_id)
    bn = lang == "bn"
    verdict = evidence["evidenceVerdict"]
    matched = txn_id is not None

    if case_type == "phishing_or_social_engineering":
        agent_summary = ("Customer reports a suspicious party requesting credentials (OTP/PIN); "
                         "customer indicates they did not share. Potential social engineering.")
        recommended_next_action = ("Do not attempt to verify the caller. Log the phishing attempt, notify "
                                   "fraud risk, and advise the customer to ignore such requests.")
        customer_reply = (
            ("এটি জানানোর জন্য এবং আপনার কোড শেয়ার না করার জন্য ধন্যবাদ। আমাদের প্রতিষ্ঠান কখনোই আপনার ওটিপি, "
             "পিন বা পাসওয়ার্ড চাইবে না। আমরা আমাদের ফ্রড টিমকে বিষয়টি জানিয়েছি। " + NUDGE_BN)
            if bn else
            ("Thank you for reporting this and for not sharing your code. Our company will never ask for your "
             "OTP, PIN, or password. We have notified our fraud team. " + NUDGE_EN))

    elif case_type == "wrong_transfer":
        if not matched:
            agent_summary = ("Customer reports a wrong transfer, but several similar transactions match and the "
                             "specific one cannot be identified.")
            recommended_next_action = ("Ask the customer for the exact transaction ID, recipient number, and time "
                                       "to disambiguate before routing to dispute resolution.")
            customer_reply = (
                ("যোগাযোগের জন্য ধন্যবাদ। সঠিক লেনদেনটি শনাক্ত করতে অনুগ্রহ করে প্রাপকের নম্বর এবং লেনদেনের "
                 "আনুমানিক সময় জানাবেন কি? " + NUDGE_BN)
                if bn else
                ("Thank you for reaching out. To find the correct transfer, could you please share the recipient's "
                 "number and the approximate time of the transaction? " + NUDGE_EN))
        elif verdict == "inconsistent":
            agent_summary = ("Customer claims a wrong transfer, but" + r + " went to a counterparty they have "
                             "transacted with repeatedly; treat the claim with caution.")
            recommended_next_action = ("Flag the apparent established-recipient contradiction on" + r + ", confirm "
                                       "intent with the customer, and have dispute resolution review before any action.")
            customer_reply = (
                ("যোগাযোগের জন্য ধন্যবাদ। আপনার লেনদেন" + r + " সংক্রান্ত বিষয়টি আমরা নোট করেছি এবং আমাদের টিম "
                 "এটি অফিসিয়াল চ্যানেলের মাধ্যমে সতর্কতার সাথে পর্যালোচনা করবে। " + NUDGE_BN)
                if bn else
                ("Thank you for contacting us. We have noted your concern regarding" + r + " and our dispute "
                 "resolution team will review it carefully through official channels. " + NUDGE_EN))
        else:
            agent_summary = ("Customer reports sending money to the wrong recipient;" + r + " matches the reported amount.")
            recommended_next_action = ("Verify" + r + ", raise a recall/hold request if eligible, and route to "
                                       "dispute resolution for recipient outreach.")
            customer_reply = (
                ("যোগাযোগের জন্য ধন্যবাদ। আপনার লেনদেন" + r + " সংক্রান্ত রিপোর্টটি আমরা নোট করেছি এবং আমাদের "
                 "ডিসপিউট রেজোলিউশন টিম এটি অফিসিয়াল চ্যানেলের মাধ্যমে পর্যালোচনা করবে। " + NUDGE_BN)
                if bn else
                ("Thank you for reaching out. We have noted your report about" + r + " and our dispute resolution "
                 "team will review it through official channels. " + NUDGE_EN))

    elif case_type == "payment_failed":
        agent_summary = ("Customer reports a failed payment with a possible balance deduction;" + r + " is recorded "
                         "in the history.")
        recommended_next_action = ("Check whether the deducted amount auto-reverses for" + r + "; if not, raise a "
                                   "reversal request with payments ops.")
        customer_reply = (
            ("জানানোর জন্য ধন্যবাদ। আমরা দেখছি একটি পেমেন্ট সম্পন্ন হয়নি; যাচাই সাপেক্ষে প্রযোজ্য কোনো অর্থ "
             "অফিসিয়াল চ্যানেলের মাধ্যমে ফেরত দেওয়া হবে। " + NUDGE_BN)
            if bn else
            ("Thank you for letting us know. We can see a payment that did not complete, and any eligible amount "
             "will be reviewed and returned through official channels. " + NUDGE_EN))

    elif case_type == "duplicate_payment":
        agent_summary = ("Customer reports being charged twice;" + r + " appears to be a duplicate of an earlier "
                         "identical charge.")
        recommended_next_action = ("Verify the suspected duplicate" + r + " with the biller; if confirmed, raise a "
                                   "reversal via payments ops.")
        customer_reply = (
            ("রিপোর্ট করার জন্য ধন্যবাদ। আমরা একটি সম্ভাব্য দ্বৈত চার্জ দেখতে পাচ্ছি এবং আমাদের টিম এটি বিলারের "
             "সাথে যাচাই করবে; যাচাই সাপেক্ষে প্রযোজ্য কোনো অর্থ অফিসিয়াল চ্যানেলের মাধ্যমে ফেরত দেওয়া হবে। " + NUDGE_BN)
            if bn else
            ("Thank you for reporting this. We can see a possible duplicate charge and our team will verify it with "
             "the biller; any eligible amount will be reviewed and returned through official channels. " + NUDGE_EN))

    elif case_type == "agent_cash_in_issue":
        agent_summary = ("Customer reports an agent cash-in not reflected in their balance;" + r + " is currently pending.")
        recommended_next_action = ("Verify the pending cash-in" + r + " with agent operations and update the customer "
                                   "once it posts.")
        customer_reply = (
            ("যোগাযোগের জন্য ধন্যবাদ। আপনার ক্যাশ ইন" + r + " বর্তমানে পেন্ডিং অবস্থায় রয়েছে; আমাদের এজেন্ট "
             "অপারেশন্স টিম এটি যাচাই করে অফিসিয়াল চ্যানেলের মাধ্যমে আপনাকে জানাবে। " + NUDGE_BN)
            if bn else
            ("Thank you for reaching out. Your cash-in" + r + " is currently pending; our agent operations team will "
             "verify it and update you through official channels. " + NUDGE_EN))

    elif case_type == "merchant_settlement_delay":
        agent_summary = ("Merchant reports a delayed settlement;" + r + " is currently pending.")
        recommended_next_action = ("Check the settlement batch status for" + r + " and provide an updated ETA via "
                                   "merchant operations.")
        customer_reply = (
            ("যোগাযোগের জন্য ধন্যবাদ। আপনার সেটেলমেন্ট" + r + " বর্তমানে পেন্ডিং অবস্থায় রয়েছে; আমাদের মার্চেন্ট "
             "অপারেশন্স টিম ব্যাচ স্ট্যাটাস যাচাই করে অফিসিয়াল চ্যানেলের মাধ্যমে আপনাকে একটি আনুমানিক সময় জানাবে।")
            if bn else
            ("Thank you for contacting us. Your settlement" + r + " is currently pending; our merchant operations "
             "team will check the batch status and update you with an ETA through official channels."))

    elif case_type == "refund_request":
        if classification["change_of_mind"]:
            agent_summary = ("Customer requests a refund for a completed merchant payment" + r + " due to a change of mind.")
            recommended_next_action = ("Explain that refunds for completed purchases depend on the merchant's policy; "
                                       "offer to help the customer reach the merchant.")
            customer_reply = (
                ("যোগাযোগের জন্য ধন্যবাদ। সম্পন্ন কেনাকাটার রিফান্ড মার্চেন্টের নীতির উপর নির্ভর করে; আমরা অফিসিয়াল "
                 "চ্যানেলের মাধ্যমে মার্চেন্টের সাথে যোগাযোগ করতে আপনাকে সাহায্য করতে পারি। " + NUDGE_BN)
                if bn else
                ("Thank you for reaching out. Refunds for completed purchases depend on the merchant's policy; we "
                 "would be glad to help you contact the merchant through official channels. " + NUDGE_EN))
        else:
            agent_summary = ("Customer disputes a payment" + r + " and requests a refund citing a service issue.")
            recommended_next_action = ("Route to dispute resolution to assess the service-failure claim against "
                                       "merchant policy for" + r + ".")
            customer_reply = (
                ("যোগাযোগের জন্য ধন্যবাদ। আপনার রিফান্ডের অনুরোধটি আমরা নোট করেছি এবং আমাদের ডিসপিউট রেজোলিউশন "
                 "টিম এটি অফিসিয়াল চ্যানেলের মাধ্যমে পর্যালোচনা করবে। " + NUDGE_BN)
                if bn else
                ("Thank you for reaching out. We have noted your refund request and our dispute resolution team "
                 "will review it through official channels. " + NUDGE_EN))

    else:  # other
        agent_summary = ("Customer raised a vague concern about their money with no specific transaction details provided.")
        recommended_next_action = ("Ask the customer for the transaction ID, amount, approximate time, and a short "
                                   "description to proceed.")
        customer_reply = (
            ("যোগাযোগের জন্য ধন্যবাদ। বিষয়টি দেখতে অনুগ্রহ করে লেনদেনের আইডি, পরিমাণ এবং আনুমানিক সময় জানাবেন কি? " + NUDGE_BN)
            if bn else
            ("Thank you for reaching out. To look into this, could you please share the transaction ID, amount, "
             "and approximate time? " + NUDGE_EN))

    return {
        "agent_summary": agent_summary,
        "recommended_next_action": recommended_next_action,
        "customer_reply": customer_reply,
    }
