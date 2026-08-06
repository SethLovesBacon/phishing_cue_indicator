import math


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




# Note: skipped href mismatches since only 2 of the ~40,000 have a href