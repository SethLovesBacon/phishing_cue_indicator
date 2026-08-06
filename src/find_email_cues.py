import pandas as pd
import csv, sys
from cue_functions import display_name_mismatch, generic_greeting, credential_or_payment_request


def main():
    csv.field_size_limit(sys.maxsize)
    df1 = pd.read_csv('src/data/CEAS_08.csv')
    df2 = pd.read_csv('src/data/Nazario.csv')
    df = pd.concat([df1, df2], ignore_index=True)

    results = pd.DataFrame()

    results['label'] = df['label']
    results['display_name_mismatch'] = df['sender'].apply(display_name_mismatch)
    results['generic_greeting'] = df['body'].apply(generic_greeting)
    results['credential_or_payment_request'] = df['body'].apply(credential_or_payment_request)


    results.to_csv('results.csv', index=False)


main()
