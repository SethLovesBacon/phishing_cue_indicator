import pandas as pd
import csv, sys
from cue_functions import (
    display_name_mismatch,
    generic_greeting,
    credential_or_payment_request,
    subdomain_depth,
    subdomain_depth_gt_1,
    subdomain_depth_gt_2,
    subdomain_depth_gt_3,
    abused_tld,
    brand_outside_domain,
    count_urls,
    single_url,
    url_count_gt_10,
    uses_url_shortener,
    urgency_or_threat_language,
    gain_framing,
    loss_framing,
    fear_exploitation,
    curiosity_exploitation,
    trust_exploitation,
)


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
    results['subdomain_depth'] = df['sender'].apply(subdomain_depth)
    results['subdomain_depth_gt_1'] = df['sender'].apply(subdomain_depth_gt_1)
    results['subdomain_depth_gt_2'] = df['sender'].apply(subdomain_depth_gt_2)
    results['subdomain_depth_gt_3'] = df['sender'].apply(subdomain_depth_gt_3)
    results['abused_tld'] = df['sender'].apply(abused_tld)
    results['brand_outside_domain'] = df['sender'].apply(brand_outside_domain)
    results['url_present'] = df['urls']
    results['url_count'] = df['body'].apply(count_urls)
    results['single_url'] = df['body'].apply(single_url)
    results['url_count_gt_10'] = df['body'].apply(url_count_gt_10)
    results['uses_url_shortener'] = df['body'].apply(uses_url_shortener)
    results['urgency_or_threat_language'] = df['body'].apply(urgency_or_threat_language)
    results['gain_framing'] = df['body'].apply(gain_framing)
    results['loss_framing'] = df['body'].apply(loss_framing)
    results['fear_exploitation'] = df['body'].apply(fear_exploitation)
    results['curiosity_exploitation'] = df['body'].apply(curiosity_exploitation)
    results['trust_exploitation'] = df['sender'].apply(trust_exploitation)


    results.to_csv('results.csv', index=False)


main()
