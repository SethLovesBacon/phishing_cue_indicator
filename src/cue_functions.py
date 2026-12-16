import math
import re
import tldextract


def count_urls(body):
    url_pattern = re.compile(r'https?://', re.IGNORECASE)
    return len(url_pattern.findall(body))


def single_url(body):
    return 1 if count_urls(body) == 1 else 0


def url_count_gt_10(body):
    return 1 if count_urls(body) > 10 else 0


def uses_url_shortener(body):
    shorteners = [
        "bit.ly",
        "tinyurl.com",
        "goo.gl",
        "t.co",
        "ow.ly",
        "is.gd",
        "buff.ly",
        "adf.ly",
        "bit.do",
        "cutt.ly",
        "rebrand.ly",
        "tiny.cc",
        "shorte.st",
        "rb.gy",
        "t.ly",
        "clck.ru",
        "cli.gs",
        "ift.tt",
        "tr.im",
        "snipurl.com",
        "j.mp",
        "v.gd",
        "x.co",
        "wp.me",
        "su.pr",
        "u.to",
        "qr.net",
    ]
    
    alternation = "|".join(re.escape(s) for s in shorteners)
    shortener_pattern = re.compile(r'(?<![\w.])(?:' + alternation + r')/', re.IGNORECASE)
    return 1 if shortener_pattern.search(body) else 0


def urgency_or_threat_language(body):
    threat_phrases = [
        "will be suspended",
        "has been suspended",
        "will be terminated",
        "will be deleted",
        "will be deactivated",
        "will be blocked",
        "will be closed",
        "will be disabled",
        "avoid suspension",
        "avoid termination",
        "permanently deleted",
        "will expire",
        "expire soon",
        "within 24 hours",
        "within 48 hours",
        "action required",
        "response required",
        "immediate action",
        "final warning",
        "verify immediately",
        "security alert",
        "suspicious activity",
        "unusual activity",
        "unusual sign",
        "account has been compromised",
        "failure to",
    ]

    text = body.lower()
    for phrase in threat_phrases:
        if phrase in text:
            return 1
    return 0


def gain_framing(body):
    gain_phrases = [
        "guaranteed",
        "jackpot",
        "free gift",
        "risk free",
        "beneficiary",
        "you've won",
        "you are a winner",
        "claim your prize",
        "claim your reward",
        "claim your winnings",
        "you've been selected",
        "free prize",
        "you have been awarded",
        "claim now",
        "pre-approved",
    ]

    text = body.lower()
    for phrase in gain_phrases:
        if phrase in text:
            return 1
    return 0


def loss_framing(body):
    loss_phrases = [
        "your account will be",
        "will be lost",
        "suspension of your",
        "termination of your",
        "closure of your account",
        "lose your account",
        "lose access",
        "otherwise your",
        "avoid losing",
        "unauthorized transaction",
        "you have been charged",
        "unauthorized charge",
        "permanently lose",
        "your access will",
        "risk losing",
    ]

    text = body.lower()
    for phrase in loss_phrases:
        if phrase in text:
            return 1
    return 0


def fear_exploitation(body):
    fear_phrases = [
        "legal action",
        "law enforcement",
        "will be arrested",
        "criminal charges",
        "criminal investigation",
        "under investigation",
        "search warrant",
        "court order",
        "lawsuit",
        "sue you",
        "police",
        "fbi",
        "irs will",
        "tax fraud",
        "device has been infected",
        "computer has been infected",
        "malware detected",
        "virus detected",
        "we are watching you",
        "we have been watching",
        "recorded you",
        "recorded a video",
        "webcam",
        "we have access to your",
        "your files have been encrypted",
        "your data will be leaked",
        "your data will be sold",
        "we know your",
        "hacked your",
        "we have hacked",
        "compromising",
        "embarrass you",
        "your contacts will",
        "will be prosecuted",
        "arrest warrant",
        "subpoena",
        "identity theft",
        "you have been hacked",
        "device is infected",
        "infected with a virus",
        "tax evasion",
        "federal law",
        "failure to comply",
        "fraud alert",
        "account has been flagged",
        "send bitcoin",
        "your password is",
        "your pc is infected",
        "urgent help",
        "covid-19",
        "coronavirus",
        "i have installed a",
        "microsoft security",
        "tech support",
        "internal revenue service",
        "stranded",
        "in the hospital",
    ]

    text = body.lower()
    for phrase in fear_phrases:
        if phrase in text:
            return 1
    return 0


def curiosity_exploitation(body):
    curiosity_phrases = [
        "pending message",
        "watch the video",
        "you have to see",
        "click to view",
        "shocking video",
        "you have received a new",
        "new voice message",
        "you have a new message from",
        "you won't believe",
        "guess who",
        "find out who",
        "find out what happened",
        "see who",
        "curious to know",
        "wants to share",
        "sent you a file",
        "photo of you",
        "someone posted",
        "check this out",
        "look inside",
    ]

    text = body.lower()
    for phrase in curiosity_phrases:
        if phrase in text:
            return 1
    return 0


def generic_greeting(body):
    generic_greetings = [
        "dear customer",
        "dear client",
        "dear user",
        "dear valued customer",
        "dear account holder",
        "dear member",
        "dear sir",
        "dear madam",
        "valued customer",
        "hello user", 
        "hello customer",
        "hello account holder",
        "hello member"
    ]
    greeting_window = 150

    window = body[:greeting_window].lower()
    for greeting in generic_greetings:
        if greeting in window:
            return 1
    return 0


def credential_or_payment_request(body):
    request_phrases = [
        "verify your account",
        "confirm your account",
        "verify your identity",
        "confirm your identity",
        "update your account",
        "update your billing",
        "your password",
        "enter your password",
        "reset your password",
        "login credentials",
        "social security number",
        "credit card number",
        "card number",
        "bank account number",
        "account number",
        "routing number",
        "cvv",
        "pin number",
        "security code",
        "account will be suspended",
        "account has been suspended",
        "account will be locked",
        "confirm your payment",
        "update your payment",
        "billing information",
    ]

    text = body.lower()
    for phrase in request_phrases:
        if phrase in text:
            return 1
    return 0


def display_name_mismatch(sender):
    components = sender.split('<')
    display_name = components[0].strip(" \"")
    display_name = display_name.split()
    #print(components)
    if len(components) == 1 or not display_name:
        return 0
    for name_part in display_name:
        if name_part.lower() in components[1].lower() and len(name_part) > 2:
            return 0
    return 1


def _extract_domain_parts(sender):
    components = sender.split('<')
    email_address = components[-1].strip(" \"<>")
    if '@' not in email_address:
        return None
    host = email_address.rsplit('@', 1)[1].strip().lower()
    return tldextract.extract(host)


def subdomain_depth(sender):
    """Raw count of dot-separated labels in the sender domain's subdomain
    part. Not itself a binary cue -- used for fine-grained analysis
    (see subdomain_depth_gt_* below for the binary threshold cues actually
    fed to the classifier)."""
    extracted = _extract_domain_parts(sender)
    if extracted is None or not extracted.subdomain:
        return 0
    return len(extracted.subdomain.split('.'))


def subdomain_depth_gt_1(sender):
    return 1 if subdomain_depth(sender) > 1 else 0


def subdomain_depth_gt_2(sender):
    return 1 if subdomain_depth(sender) > 2 else 0


def subdomain_depth_gt_3(sender):
    return 1 if subdomain_depth(sender) > 3 else 0


def abused_tld(sender):
    abused_tlds = [
        "info",
        "xyz",
        "top",
        "club",
        "company",
        "international",
        "live",
        "online",
        "site",
        "click",
        "work",
        "icu",
        "cyou",
        "monster",
        "cfd",
        "sbs",
        "tk",
        "ml",
        "ga",
        "cf",
        "gq",
    ]
    extracted = _extract_domain_parts(sender)
    if extracted is None:
        return 0
    return 1 if extracted.suffix in abused_tlds else 0


def watched_brands():
    return [
        "paypal",
        "amazon",
        "apple",
        "microsoft",
        "chase",
        "usaa",
        "google",
        "facebook",
        "netflix",
        "instagram",
        "linkedin",
        "dropbox",
        "docusign",
        "wellsfargo",
        "bankofamerica",
        "citibank",
        "ebay",
        "fedex",
        "dhl",
        "irs",
        "coinbase",
    ]


def brand_outside_domain(sender):
    brands = watched_brands()
    extracted = _extract_domain_parts(sender)
    if extracted is None:
        return 0
    for brand in brands:
        if re.search(r'\b' + re.escape(brand) + r'\b', extracted.subdomain) and extracted.domain != brand:
            return 1
    return 0


def trust_exploitation(sender):
    brands = watched_brands()
    components = sender.split('<')
    if len(components) == 1:
        return 0
    display_name = components[0].strip(' "').lower()
    extracted = _extract_domain_parts(sender)
    if extracted is None:
        return 0
    for brand in brands:
        if re.search(r'\b' + re.escape(brand) + r'\b', display_name) and extracted.domain != brand:
            return 1
    return 0


# Note: skipped href mismatches since only 2 of the ~40,000 have a href